"""Track moving image-space event clusters from emulated event streams.

Tracks represent coherent event activity, not semantic objects such as
"person" or "chair". A conventional webcam cannot identify object classes from
events alone without an additional trained detector.
"""
from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Iterable

import cv2
import numpy as np

from .event_generator import Event


@dataclass
class _Track:
    identifier: int
    centroid: tuple[float, float]
    timestamp: float
    velocity_px_s: tuple[float, float] = (0.0, 0.0)
    age: int = 1


class EventObjectTracker:
    """Detect event blobs and associate them by nearest recent centroid."""

    def __init__(self, width: int, height: int, min_area_pixels: int = 180,
                 association_distance_px: float = 55.0, max_track_age_ms: float = 300.0,
                 motion_threshold_px_s: float = 25.0, min_confirmed_age: int = 2,
                 max_displayed_tracks: int = 5) -> None:
        self.width, self.height = width, height
        self.min_area_pixels = min_area_pixels
        self.association_distance_px = association_distance_px
        self.max_track_age_seconds = max_track_age_ms / 1000.0
        self.motion_threshold_px_s = motion_threshold_px_s
        self.min_confirmed_age = min_confirmed_age
        self.max_displayed_tracks = max_displayed_tracks
        self._tracks: dict[int, _Track] = {}
        self._next_identifier = 1

    def reset(self) -> None:
        self._tracks.clear()
        self._next_identifier = 1

    def _detections(self, events: Iterable[Event]) -> list[tuple[int, int, int, int, tuple[float, float], int]]:
        activity = np.zeros((self.height, self.width), dtype=np.uint8)
        for event in events:
            activity[event.y, event.x] = 255
        # Connect neighbouring events from the same moving contour without
        # joining distant scene features.
        kernel = np.ones((7, 7), dtype=np.uint8)
        activity = cv2.morphologyEx(activity, cv2.MORPH_CLOSE, kernel)
        activity = cv2.dilate(activity, kernel, iterations=1)
        count, _, stats, centroids = cv2.connectedComponentsWithStats(activity)
        detections = [(int(stats[i, cv2.CC_STAT_LEFT]), int(stats[i, cv2.CC_STAT_TOP]),
                 int(stats[i, cv2.CC_STAT_WIDTH]), int(stats[i, cv2.CC_STAT_HEIGHT]),
                 (float(centroids[i][0]), float(centroids[i][1])), int(stats[i, cv2.CC_STAT_AREA]))
                for i in range(1, count) if stats[i, cv2.CC_STAT_AREA] >= self.min_area_pixels]
        return sorted(detections, key=lambda item: item[-1], reverse=True)[:self.max_displayed_tracks]

    def update(self, events: list[Event], timestamp: float) -> list[dict[str, object]]:
        """Associate current event clusters and return serialisable track data."""
        expired = [key for key, track in self._tracks.items() if timestamp - track.timestamp > self.max_track_age_seconds]
        for key in expired:
            del self._tracks[key]
        results: list[dict[str, object]] = []
        used: set[int] = set()
        for x, y, width, height, centroid, area in self._detections(events):
            candidates = [(math.dist(centroid, track.centroid), key, track)
                          for key, track in self._tracks.items() if key not in used]
            candidates = [item for item in candidates if item[0] <= self.association_distance_px]
            if candidates:
                _, identifier, track = min(candidates, key=lambda item: item[0])
                dt = max(timestamp - track.timestamp, 1e-6)
                velocity = ((centroid[0] - track.centroid[0]) / dt, (centroid[1] - track.centroid[1]) / dt)
                track.centroid, track.timestamp, track.velocity_px_s, track.age = centroid, timestamp, velocity, track.age + 1
            else:
                identifier, velocity = self._next_identifier, (0.0, 0.0)
                self._next_identifier += 1
                self._tracks[identifier] = _Track(identifier, centroid, timestamp)
            used.add(identifier)
            speed = math.hypot(*velocity)
            if self._tracks[identifier].age >= self.min_confirmed_age:
                results.append({"id": identifier, "bbox": (x, y, width, height), "centroid": centroid,
                                "area_pixels": area, "velocity_px_s": velocity, "speed_px_s": speed,
                                "is_moving": speed >= self.motion_threshold_px_s})
        return results
