"""Coordinates USB capture, emulated events, filtering, and time surfaces."""
from __future__ import annotations

import time
from typing import Optional
import numpy as np
from perception.camera import Camera
from .event_generator import EventGenerator
from .event_filter import ActivityFilter
from .time_surface import TimeSurface
from .object_tracking import EventObjectTracker
from .optical_flow import EventOpticalFlow


class NeuromorphicManager:
    """A reusable emulated-event pipeline; no robot motion is controlled."""
    def __init__(self, camera: Optional[Camera] = None, generator: Optional[EventGenerator] = None) -> None:
        self.camera = camera or Camera()
        self.generator = generator or EventGenerator()
        self._filter: ActivityFilter | None = None
        self._surface: TimeSurface | None = None
        self._tracker: EventObjectTracker | None = None
        self._optical_flow = EventOpticalFlow()

    def initialize(self) -> None:
        self.camera.open()

    def shutdown(self) -> None:
        self.camera.release()
        self.generator.reset()
        if self._filter: self._filter.reset()
        if self._surface: self._surface.reset()
        if self._tracker: self._tracker.reset()
        self._optical_flow.reset()

    def process(self, frame: Optional[np.ndarray] = None, timestamp: Optional[float] = None) -> dict[str, object]:
        """Process one frame and return raw/filtered events plus a time surface."""
        started = time.perf_counter()
        if frame is None:
            captured = self.camera.read(); frame, timestamp = captured.image, captured.timestamp
        if timestamp is None: timestamp = time.perf_counter()
        height, width = frame.shape[:2]
        if self._filter is None or self._surface is None or self._tracker is None:
            self._filter, self._surface = ActivityFilter(width, height), TimeSurface(width, height)
            self._tracker = EventObjectTracker(width, height)
        raw = self.generator.generate(frame, timestamp)
        filtered = self._filter.apply(raw)
        surface = self._surface.update(filtered, timestamp)
        regions = self._surface.active_regions(filtered, width, height)
        tracks = self._tracker.update(filtered, timestamp)
        flow = self._optical_flow.update(surface, timestamp)
        return {"frame": frame, "timestamp": timestamp, "raw_events": raw, "events": filtered,
                "time_surface": surface, "active_regions": regions, "tracks": tracks,
                "motion_detected": any(track["is_moving"] for track in tracks), "optical_flow": flow,
                "processing_time_ms": (time.perf_counter() - started) * 1000}
