"""OpenCV visualisations for signed event data."""
from __future__ import annotations

import numpy as np
import cv2
from .event_generator import Event


class EventVisualizer:
    @staticmethod
    def render_events(shape: tuple[int, int], events: list[Event]) -> np.ndarray:
        """Black canvas with ON events red and OFF events blue."""
        height, width = shape
        image = np.zeros((height, width, 3), dtype=np.uint8)
        for event in events:
            image[event.y, event.x] = (0, 0, 255) if event.polarity > 0 else (255, 0, 0)
        return image

    @staticmethod
    def render_surface(surface: np.ndarray) -> np.ndarray:
        positive = np.clip(surface, 0, 1)
        negative = np.clip(-surface, 0, 1)
        image = np.zeros((*surface.shape, 3), dtype=np.uint8)
        image[..., 2] = (positive * 255).astype(np.uint8)
        image[..., 0] = (negative * 255).astype(np.uint8)
        return cv2.GaussianBlur(image, (3, 3), 0)

    @staticmethod
    def render_flow(flow_px_s: np.ndarray | None, background: np.ndarray, step: int = 24,
                    min_speed_px_s: float = 20.0) -> np.ndarray:
        """Overlay sparse motion arrows from event-derived optical flow."""
        image = background.copy()
        if flow_px_s is None:
            cv2.putText(image, "Collecting first event surface...", (12, 28), cv2.FONT_HERSHEY_SIMPLEX, .65, (255, 255, 255), 2)
            return image
        height, width = flow_px_s.shape[:2]
        for y in range(step // 2, height, step):
            for x in range(step // 2, width, step):
                dx, dy = flow_px_s[y, x]
                speed = float(np.hypot(dx, dy))
                if speed < min_speed_px_s:
                    continue
                scale = min(0.08, 20.0 / speed)
                end = (int(x + dx * scale), int(y + dy * scale))
                cv2.arrowedLine(image, (x, y), end, (0, 255, 0), 1, cv2.LINE_AA, tipLength=.35)
        cv2.putText(image, "Event optical flow (green arrows; px/s)", (12, 28), cv2.FONT_HERSHEY_SIMPLEX, .55, (255,255,255), 2)
        return image
