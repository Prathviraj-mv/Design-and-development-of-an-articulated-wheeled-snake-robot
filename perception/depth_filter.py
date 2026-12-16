"""Edge-conscious spatial and temporal filtering for metric depth maps."""
from __future__ import annotations
import cv2
import numpy as np

class DepthFilter:
    def __init__(self, median_kernel: int = 3, bilateral_diameter: int = 5, bilateral_sigma_color: float = .25, bilateral_sigma_space: float = 3., temporal_alpha: float = .65) -> None:
        if median_kernel < 1 or median_kernel % 2 == 0 or not 0 < temporal_alpha <= 1: raise ValueError("median_kernel must be positive odd and temporal_alpha in (0, 1].")
        self.median_kernel, self.bilateral_diameter = median_kernel, bilateral_diameter
        self.bilateral_sigma_color, self.bilateral_sigma_space, self.temporal_alpha = bilateral_sigma_color, bilateral_sigma_space, temporal_alpha
        self._previous: np.ndarray | None = None
    def reset(self) -> None: self._previous = None
    def apply(self, depth: np.ndarray) -> np.ndarray:
        """Filter valid pixels; invalid pixels remain NaN rather than becoming obstacles."""
        src = np.asarray(depth, dtype=np.float32); valid = np.isfinite(src) & (src > 0)
        if not valid.any(): return np.full_like(src, np.nan, dtype=np.float32)
        work = np.where(valid, src, float(np.nanmedian(src[valid]))).astype(np.float32)
        if self.median_kernel > 1: work = cv2.medianBlur(work, self.median_kernel)
        if self.bilateral_diameter > 1: work = cv2.bilateralFilter(work, self.bilateral_diameter, self.bilateral_sigma_color, self.bilateral_sigma_space)
        work[~valid] = np.nan
        if self._previous is not None and self._previous.shape == work.shape:
            both = valid & np.isfinite(self._previous); work[both] = self.temporal_alpha * work[both] + (1 - self.temporal_alpha) * self._previous[both]
        self._previous = work.copy(); return work
