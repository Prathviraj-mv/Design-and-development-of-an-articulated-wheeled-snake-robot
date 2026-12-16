"""Generate signed brightness-change events from webcam frames.

This emulates an event camera; it is not a replacement for a physical sensor.
"""
from __future__ import annotations

from dataclasses import dataclass
import numpy as np
import cv2


@dataclass(frozen=True)
class Event:
    """One contrast event: image position, timestamp, and polarity (+1/-1)."""
    x: int
    y: int
    timestamp: float
    polarity: int


class EventGenerator:
    """Create ON/OFF events when log-intensity contrast crosses a threshold."""

    def __init__(self, contrast_threshold: float = 0.28, refractory_ms: float = 20.0,
                 max_events_per_frame: int = 25_000, spatial_blur_kernel: int = 3,
                 compensate_global_illumination: bool = True) -> None:
        if contrast_threshold <= 0 or refractory_ms < 0 or max_events_per_frame < 1:
            raise ValueError("Invalid event-generator configuration.")
        self.contrast_threshold = contrast_threshold
        self.refractory_seconds = refractory_ms / 1000.0
        self.max_events_per_frame = max_events_per_frame
        if spatial_blur_kernel < 1 or spatial_blur_kernel % 2 == 0:
            raise ValueError("spatial_blur_kernel must be a positive odd number.")
        self.spatial_blur_kernel = spatial_blur_kernel
        self.compensate_global_illumination = compensate_global_illumination
        self._reference_log: np.ndarray | None = None
        self._last_event_time: np.ndarray | None = None

    def reset(self) -> None:
        self._reference_log = None
        self._last_event_time = None

    def generate(self, frame_bgr: np.ndarray, timestamp: float) -> list[Event]:
        """Return events for a BGR frame; the first frame only initialises state."""
        gray = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2GRAY)
        # Reject one-pixel webcam noise before converting brightness changes to
        # events. This keeps physical contours while removing sensor sparkle.
        if self.spatial_blur_kernel > 1:
            gray = cv2.GaussianBlur(gray, (self.spatial_blur_kernel, self.spatial_blur_kernel), 0)
        gray = gray.astype(np.float32)
        current = np.log1p(gray)  # Stable log intensity; avoids log(0).
        if self._reference_log is None or self._reference_log.shape != current.shape:
            self._reference_log = current
            self._last_event_time = np.full(current.shape, -np.inf, dtype=np.float64)
            return []
        assert self._last_event_time is not None
        delta = current - self._reference_log
        if self.compensate_global_illumination:
            # Webcam auto-exposure changes almost every pixel together. A DVS
            # should report local contrast changes, not a global brightness
            # pulse, so remove the robust whole-frame log-intensity shift.
            delta = delta - np.median(delta)
        candidates = np.abs(delta) >= self.contrast_threshold
        if self.refractory_seconds:
            candidates &= (timestamp - self._last_event_time) >= self.refractory_seconds
        ys, xs = np.nonzero(candidates)
        if len(xs) > self.max_events_per_frame:
            # Retain strongest changes, protecting downstream memory/latency.
            strengths = np.abs(delta[ys, xs])
            chosen = np.argpartition(strengths, -self.max_events_per_frame)[-self.max_events_per_frame:]
            ys, xs = ys[chosen], xs[chosen]
        polarities = np.where(delta[ys, xs] >= 0, 1, -1)
        self._last_event_time[ys, xs] = timestamp
        # Integrating from the previous threshold crossing produces repeated
        # events for sustained large contrast, like an event sensor.
        self._reference_log[ys, xs] += polarities * self.contrast_threshold
        return [Event(int(x), int(y), timestamp, int(p)) for x, y, p in zip(xs, ys, polarities)]
