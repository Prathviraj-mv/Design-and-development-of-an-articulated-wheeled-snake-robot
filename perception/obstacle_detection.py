"""Robust three-region obstacle detection from metric depth."""
from __future__ import annotations
import cv2
import numpy as np

class ObstacleDetector:
    """Reject small noisy blobs before reporting obstacles."""
    def __init__(self, threshold_m: float = 5, min_area_pixels: int = 100, morphology_kernel: int = 5) -> None:
        self.threshold_m, self.min_area_pixels, self.morphology_kernel = threshold_m, min_area_pixels, morphology_kernel
    def detect(self, depth: np.ndarray) -> tuple[np.ndarray, dict[str, object]]:
        valid = np.isfinite(depth) & (depth > 0)
        mask = (valid & (depth <= self.threshold_m)).astype(np.uint8)
        kernel = np.ones((self.morphology_kernel, self.morphology_kernel), np.uint8)
        mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel)
        count, labels, stats, _ = cv2.connectedComponentsWithStats(mask)
        cleaned = np.zeros_like(mask)
        for label in range(1, count):
            if stats[label, cv2.CC_STAT_AREA] >= self.min_area_pixels: cleaned[labels == label] = 255
        _, w = depth.shape; regions: dict[str, dict[str, float | bool]] = {}
        for name, start, end in (("left", 0, w // 3), ("centre", w // 3, 2*w // 3), ("right", 2*w // 3, w)):
            d, m, v = depth[:,start:end], cleaned[:,start:end] > 0, valid[:,start:end]
            values = d[m & v]
            regions[name] = {"nearest_depth_m": float(np.min(values)) if values.size else float("inf"), "obstacle_percent": float(100 * m.sum() / m.size), "has_obstacle": bool(m.any())}
        nearest = min(item["nearest_depth_m"] for item in regions.values())
        return cleaned, {"threshold_m": self.threshold_m, "regions": regions, "nearest_obstacle_depth_m": nearest, "obstacle_pixel_percent": float(100 * (cleaned > 0).sum() / cleaned.size)}
