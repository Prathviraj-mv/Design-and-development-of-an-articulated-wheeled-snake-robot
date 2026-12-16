"""Depth Anything V2 Metric ViT-B inference wrapper."""
from __future__ import annotations
from contextlib import nullcontext
from pathlib import Path
import sys, time
from typing import Any, Optional
import numpy as np
import torch

class DepthEstimator:
    """Load the project-local Metric VKITTI ViT-B checkpoint exactly once."""
    _CONFIG = {"encoder": "vitb", "features": 128, "out_channels": [96, 192, 384, 768]}
    def __init__(self, checkpoint: Optional[str | Path] = None, input_size: int = 384, max_depth_m: float = 80.0, use_fp16: bool = True) -> None:
        root = Path(__file__).resolve().parents[1]
        metric_dir = root / "Depth-Anything-V2" / "metric_depth"
        self.checkpoint = Path(checkpoint) if checkpoint else metric_dir / "checkpoints" / "depth_anything_v2_metric_vkitti_vitb.pth"
        self.input_size, self.max_depth_m = input_size, max_depth_m
        self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        self.use_fp16 = use_fp16 and self.device.type == "cuda"
        if not self.checkpoint.is_file(): raise FileNotFoundError(f"Depth checkpoint not found: {self.checkpoint}")
        if str(metric_dir) not in sys.path: sys.path.insert(0, str(metric_dir))
        try:
            from depth_anything_v2.dpt import DepthAnythingV2
        except ImportError as exc: raise ImportError(f"Cannot import Depth Anything V2 from {metric_dir}") from exc
        self._model: Any = DepthAnythingV2(**self._CONFIG, max_depth=max_depth_m)
        self._model.load_state_dict(torch.load(self.checkpoint, map_location="cpu", weights_only=True), strict=True)
        self._model.to(self.device).eval(); self.last_inference_ms = 0.0
    def estimate(self, frame_bgr: np.ndarray) -> tuple[np.ndarray, float]:
        """Return HxW metric depth in metres as float32 and inference duration in ms."""
        if frame_bgr.ndim != 3 or frame_bgr.shape[2] != 3: raise ValueError("frame_bgr must be an HxWx3 BGR image.")
        started = time.perf_counter()
        autocast = torch.autocast("cuda", dtype=torch.float16) if self.use_fp16 else nullcontext()
        with torch.inference_mode(), autocast: result = self._model.infer_image(frame_bgr, input_size=self.input_size)
        if self.device.type == "cuda": torch.cuda.synchronize(self.device)
        self.last_inference_ms = (time.perf_counter() - started) * 1000
        depth = np.asarray(result, dtype=np.float32)
        depth[~np.isfinite(depth) | (depth <= 0) | (depth > self.max_depth_m)] = np.nan
        return depth, self.last_inference_ms
