"""Simple spatio-temporal denoising for emulated events."""
from __future__ import annotations

import numpy as np
from .event_generator import Event


class ActivityFilter:
    """Keep events with a recent event in their local spatial neighbourhood."""

    def __init__(self, width: int, height: int, radius: int = 1, time_window_ms: float = 45.0,
                 min_neighbours: int = 3) -> None:
        if width < 1 or height < 1 or radius < 0 or time_window_ms <= 0 or min_neighbours < 1:
            raise ValueError("Invalid activity-filter configuration.")
        self.width, self.height, self.radius = width, height, radius
        self.time_window_seconds = time_window_ms / 1000.0
        self.min_neighbours = min_neighbours
        self._last_activity = np.full((height, width), -np.inf, dtype=np.float64)

    def reset(self) -> None:
        self._last_activity.fill(-np.inf)

    def apply(self, events: list[Event]) -> list[Event]:
        accepted: list[Event] = []
        for event in events:
            y0, y1 = max(0, event.y - self.radius), min(self.height, event.y + self.radius + 1)
            x0, x1 = max(0, event.x - self.radius), min(self.width, event.x + self.radius + 1)
            neighbourhood = self._last_activity[y0:y1, x0:x1]
            # Isolated webcam flicker should never look like motion. Require
            # multiple nearby events in the recent time neighbourhood.
            active = np.count_nonzero(event.timestamp - neighbourhood <= self.time_window_seconds) >= self.min_neighbours
            self._last_activity[event.y, event.x] = event.timestamp
            if active:
                accepted.append(event)
        return accepted
