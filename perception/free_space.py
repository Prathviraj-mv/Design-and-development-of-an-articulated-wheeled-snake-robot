"""Advisory image-space clearance estimates independent of robot movement."""
from __future__ import annotations
import numpy as np

class FreeSpaceEstimator:
    def estimate(self, depth: np.ndarray, obstacle_mask: np.ndarray | None = None) -> dict[str, object]:
        valid = np.isfinite(depth) & (depth > 0)
        blocked = np.zeros_like(valid) if obstacle_mask is None else obstacle_mask.astype(bool)
        w = depth.shape[1]; regions: dict[str, dict[str, float]] = {}
        for name, start, end in (("left", 0, w // 3), ("centre", w // 3, 2*w // 3), ("right", 2*w // 3, w)):
            region_valid, region_free, d = valid[:,start:end], valid[:,start:end] & ~blocked[:,start:end], depth[:,start:end]
            values = d[region_free]
            regions[name] = {"valid_percent": float(100 * region_valid.sum() / region_valid.size), "free_percent": float(100 * region_free.sum() / region_free.size), "clearance_m": float(np.percentile(values, 25)) if values.size else 0.0}
        best = max(regions, key=lambda key: (regions[key]["clearance_m"], regions[key]["free_percent"]))
        return {"regions": regions, "greatest_apparent_clearance": best}
