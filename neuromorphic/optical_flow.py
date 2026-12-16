"""Dense optical flow computed from consecutive event time surfaces."""
from __future__ import annotations

import cv2
import numpy as np


class EventOpticalFlow:
    """Estimate image-space motion from the event time-surface sequence.

    This uses Farneback flow on event-derived surfaces, never on the original
    RGB webcam frames. The output is therefore an event-based motion estimate.
    """

    def __init__(self, pyr_scale: float = 0.5, levels: int = 3, winsize: int = 15,
                 iterations: int = 3, poly_n: int = 5, poly_sigma: float = 1.2) -> None:
        self.pyr_scale, self.levels, self.winsize = pyr_scale, levels, winsize
        self.iterations, self.poly_n, self.poly_sigma = iterations, poly_n, poly_sigma
        self._previous: np.ndarray | None = None
        self._timestamp: float | None = None

    def reset(self) -> None:
        self._previous = None
        self._timestamp = None

    @staticmethod
    def _as_image(surface: np.ndarray) -> np.ndarray:
        # Signed time surface [-1, 1] becomes a stable 8-bit contrast image.
        return np.clip((surface + 1.0) * 127.5, 0, 255).astype(np.uint8)

    def update(self, surface: np.ndarray, timestamp: float) -> tuple[np.ndarray, float] | None:
        """Return (pixels-per-second flow, elapsed seconds), or None initially."""
        current = self._as_image(surface)
        if self._previous is None or self._previous.shape != current.shape or self._timestamp is None:
            self._previous, self._timestamp = current, timestamp
            return None
        dt = timestamp - self._timestamp
        if dt <= 0 or dt > 1.0:
            self._previous, self._timestamp = current, timestamp
            return None
        flow_per_frame = cv2.calcOpticalFlowFarneback(
            self._previous, current, None, self.pyr_scale, self.levels, self.winsize,
            self.iterations, self.poly_n, self.poly_sigma, 0,
        )
        self._previous, self._timestamp = current, timestamp
        return flow_per_frame / dt, dt
