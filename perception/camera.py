"""Low-latency USB camera acquisition."""
from __future__ import annotations
from dataclasses import dataclass
import time
from typing import Optional
import cv2
import numpy as np

@dataclass(frozen=True)
class CameraFrame:
    """A BGR image with monotonic capture timestamp in seconds."""
    image: np.ndarray
    timestamp: float

class Camera:
    """Own an OpenCV camera capture with small driver-side buffering."""
    def __init__(self, index: int = 0, width: int = 640, height: int = 480, backend: Optional[int] = None) -> None:
        self.index, self.width, self.height, self.backend = index, width, height, backend
        self._capture: Optional[cv2.VideoCapture] = None
    @property
    def is_open(self) -> bool:
        return self._capture is not None and self._capture.isOpened()
    def open(self) -> None:
        if self.is_open: return
        if self.backend is not None:
            candidates = [self.backend]
        else:
            # USB cameras can be exposed through different Windows backends.
            candidates = [api for api in (getattr(cv2, "CAP_DSHOW", None), getattr(cv2, "CAP_MSMF", None), cv2.CAP_ANY)
                          if api is not None]
        for api in dict.fromkeys(candidates):
            capture = cv2.VideoCapture(self.index) if api == cv2.CAP_ANY else cv2.VideoCapture(self.index, api)
            if not capture.isOpened():
                capture.release()
                continue
            capture.set(cv2.CAP_PROP_FRAME_WIDTH, self.width)
            capture.set(cv2.CAP_PROP_FRAME_HEIGHT, self.height)
            capture.set(cv2.CAP_PROP_BUFFERSIZE, 1)
            self._capture = capture
            return
        raise RuntimeError(
            f"Unable to open camera index {self.index} with DirectShow, Media Foundation, or OpenCV auto backend. "
            f"Try another USB camera index with --camera 0 or --camera 2."
        )
    def read(self) -> CameraFrame:
        if not self.is_open: raise RuntimeError("Camera is not open; call open() first.")
        assert self._capture is not None
        ok, image = self._capture.read()
        if not ok or image is None: raise RuntimeError("Camera frame capture failed.")
        return CameraFrame(image=image, timestamp=time.perf_counter())
    def release(self) -> None:
        if self._capture is not None: self._capture.release(); self._capture = None
    def __enter__(self) -> "Camera": self.open(); return self
    def __exit__(self, *_: object) -> None: self.release()
