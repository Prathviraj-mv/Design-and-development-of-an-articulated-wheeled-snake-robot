"""Crop phone-video frames and select sharp, evenly spaced reconstruction views."""
from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path

import cv2
import numpy as np


@dataclass(frozen=True)
class PreparedVideo:
    source: Path
    cropped_video: Path
    frames_dir: Path
    frame_paths: list[Path]
    original_size: tuple[int, int]
    cropped_size: tuple[int, int]
    source_fps: float


def discover_video(input_dir: Path) -> Path:
    """Require exactly one supported source video in ``input_dir``."""
    videos = sorted(path for path in input_dir.iterdir() if path.suffix.lower() in {".mp4", ".mov", ".avi", ".mkv"})
    if not videos:
        raise FileNotFoundError(f"No video found in {input_dir}. Add one MP4, MOV, AVI, or MKV file.")
    if len(videos) > 1:
        raise RuntimeError(f"Found multiple videos in {input_dir}; keep exactly one or pass --video explicitly.")
    return videos[0]


def prepare_video(video: Path, output_dir: Path, sample_fps: float = 1.0,
                  minimum_sharpness: float = 35.0, max_frames: int = 12) -> PreparedVideo:
    """Seek to evenly spread, full-resolution video views without cropping."""
    if sample_fps <= 0 or max_frames < 3:
        raise ValueError("sample_fps must be positive and max_frames must be at least 3.")
    capture = cv2.VideoCapture(str(video))
    if not capture.isOpened():
        raise RuntimeError(f"Unable to open video: {video}")
    fps = capture.get(cv2.CAP_PROP_FPS) or 30.0
    width, height = round(capture.get(cv2.CAP_PROP_FRAME_WIDTH)), round(capture.get(cv2.CAP_PROP_FRAME_HEIGHT))
    total_frames = round(capture.get(cv2.CAP_PROP_FRAME_COUNT))
    # Use the requested number of views, evenly spanning real source-frame
    # indices. Phone-video timestamp metadata can be unreliable, so it must
    # not silently reduce reconstruction coverage.
    candidate_count = min(max_frames, total_frames)
    if candidate_count < 3:
        raise RuntimeError("The source video has fewer than three frames; use a longer video.")
    frames_dir = output_dir / "frames"
    frames_dir.mkdir(parents=True, exist_ok=True)
    # The input already is the full-frame source. Avoid an expensive duplicate
    # encode and seek directly to the views used by the GPU reconstruction.
    source_indices = np.linspace(0, max(total_frames - 1, 0), candidate_count, dtype=int)
    accepted: list[Path] = []
    try:
        for source_index in source_indices:
            capture.set(cv2.CAP_PROP_POS_FRAMES, int(source_index))
            ok, frame = capture.read()
            if not ok:
                continue
            sharpness = float(cv2.Laplacian(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY), cv2.CV_64F).var())
            if sharpness >= minimum_sharpness:
                # PNG avoids introducing further colour loss after the source
                # video has already been decoded by OpenCV.
                path = frames_dir / f"frame_{len(accepted):04d}.png"
                cv2.imwrite(str(path), frame)
                accepted.append(path)
    finally:
        capture.release()
    if len(accepted) < 3:
        raise RuntimeError("Fewer than three sharp sampled frames were found. Lower --minimum-sharpness or use a clearer video.")
    metadata = {"source": str(video), "crop_margin_per_side": 0.0, "original_size": [width, height],
                "processed_size": [width, height], "source_fps": fps, "sample_fps": sample_fps,
                "selected_views": candidate_count,
                "minimum_sharpness": minimum_sharpness, "sampled_frame_count": len(accepted)}
    (output_dir / "preparation_metadata.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    return PreparedVideo(video, video, frames_dir, accepted, (width, height), (width, height), fps)
