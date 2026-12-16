"""Decaying event time surface and image-space activity summaries."""
from __future__ import annotations

import numpy as np
from .event_generator import Event


class TimeSurface:
    def __init__(self, width: int, height: int, decay_ms: float = 100.0) -> None:
        if decay_ms <= 0:
            raise ValueError("decay_ms must be positive.")
        self.decay_seconds = decay_ms / 1000.0
        self._positive = np.full((height, width), -np.inf, dtype=np.float64)
        self._negative = np.full((height, width), -np.inf, dtype=np.float64)

    def reset(self) -> None:
        self._positive.fill(-np.inf)
        self._negative.fill(-np.inf)

    def update(self, events: list[Event], timestamp: float) -> np.ndarray:
        """Return a float32 signed surface in [-1, 1], red=ON and blue=OFF."""
        for event in events:
            (self._positive if event.polarity > 0 else self._negative)[event.y, event.x] = event.timestamp
        pos = np.exp(-np.maximum(0.0, timestamp - self._positive) / self.decay_seconds)
        neg = np.exp(-np.maximum(0.0, timestamp - self._negative) / self.decay_seconds)
        pos[~np.isfinite(pos)] = 0.0
        neg[~np.isfinite(neg)] = 0.0
        return (pos - neg).astype(np.float32)

    @staticmethod
    def active_regions(events: list[Event], width: int, height: int, cells_x: int = 3, cells_y: int = 3) -> list[dict[str, int]]:
        """Count events in a coarse grid; useful for motion awareness only."""
        counts = np.zeros((cells_y, cells_x), dtype=np.int32)
        for event in events:
            col = min(cells_x - 1, event.x * cells_x // width)
            row = min(cells_y - 1, event.y * cells_y // height)
            counts[row, col] += 1
        return [{"row": row, "column": col, "events": int(counts[row, col])}
                for row in range(cells_y) for col in range(cells_x)]
