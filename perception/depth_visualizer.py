"""Stable depth-map display utilities; they never alter numerical depth."""
from __future__ import annotations
import cv2
import numpy as np

class DepthVisualizer:
    _MAPS = {"TURBO": cv2.COLORMAP_TURBO, "JET": cv2.COLORMAP_JET, "INFERNO": cv2.COLORMAP_INFERNO, "VIRIDIS": cv2.COLORMAP_VIRIDIS, "PLASMA": cv2.COLORMAP_PLASMA, "MAGMA": cv2.COLORMAP_MAGMA}
    def __init__(self, color_map: str = "TURBO", min_depth_m: float = .2, max_depth_m: float = 10.) -> None:
        if color_map.upper() not in self._MAPS or max_depth_m <= min_depth_m: raise ValueError("Unsupported colour map or invalid depth range.")
        self.color_map, self.min_depth_m, self.max_depth_m = color_map.upper(), min_depth_m, max_depth_m
    def colorize(self, depth: np.ndarray, grayscale: bool = False) -> np.ndarray:
        source = np.asarray(depth, dtype=np.float32)
        valid = np.isfinite(source)
        normalized = np.clip((np.where(valid, source, self.max_depth_m) - self.min_depth_m) / (self.max_depth_m - self.min_depth_m), 0, 1)
        image = ((1 - normalized) * 255).astype(np.uint8); image[~valid] = 0
        return cv2.cvtColor(image, cv2.COLOR_GRAY2BGR) if grayscale else cv2.applyColorMap(image, self._MAPS[self.color_map])
    def with_legend(self, depth: np.ndarray, height: int | None = None) -> np.ndarray:
        visual = self.colorize(depth); h = height or visual.shape[0]
        legend = cv2.applyColorMap(np.linspace(255, 0, h, dtype=np.uint8).reshape(h, 1), self._MAPS[self.color_map]); legend = cv2.resize(legend, (48, h), interpolation=cv2.INTER_NEAREST)
        for y, metres in ((15, self.max_depth_m), (h - 8, self.min_depth_m)): cv2.putText(legend, f"{metres:g}", (1, y), cv2.FONT_HERSHEY_SIMPLEX, .35, (255,255,255), 1, cv2.LINE_AA)
        return np.hstack((visual, legend))
