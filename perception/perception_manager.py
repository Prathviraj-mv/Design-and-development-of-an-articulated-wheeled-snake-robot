"""Central, movement-free orchestration of the perception pipeline."""
from __future__ import annotations
import time
from typing import Optional
import numpy as np
from .camera import Camera
from .depth_estimator import DepthEstimator
from .depth_filter import DepthFilter
from .obstacle_detection import ObstacleDetector
from .free_space import FreeSpaceEstimator

class PerceptionManager:
    """Produces an advisory perception result; it never controls robot movement."""
    def __init__(self, camera: Optional[Camera] = None, estimator: Optional[DepthEstimator] = None, depth_filter: Optional[DepthFilter] = None, obstacle_detector: Optional[ObstacleDetector] = None, free_space: Optional[FreeSpaceEstimator] = None) -> None:
        self.camera = camera or Camera(); self.estimator = estimator or DepthEstimator(); self.depth_filter = depth_filter or DepthFilter(); self.obstacle_detector = obstacle_detector or ObstacleDetector(); self.free_space = free_space or FreeSpaceEstimator()
    def initialize(self) -> None: self.camera.open()
    def shutdown(self) -> None: self.camera.release(); self.depth_filter.reset()
    def process(self, frame: Optional[np.ndarray] = None) -> dict[str, object]:
        """Process a supplied BGR frame, or capture one when omitted."""
        started = time.perf_counter(); timestamp = time.perf_counter()
        if frame is None:
            captured = self.camera.read(); frame, timestamp = captured.image, captured.timestamp
        raw, inference_ms = self.estimator.estimate(frame); filtered = self.depth_filter.apply(raw)
        obstacle_mask, obstacles = self.obstacle_detector.detect(filtered); free = self.free_space.estimate(filtered, obstacle_mask)
        regions = free["regions"]; recommended = free["greatest_apparent_clearance"]
        return {"timestamp": timestamp, "original_frame": frame, "raw_depth": raw, "filtered_depth": filtered, "obstacle_mask": obstacle_mask, "obstacles": obstacles, "free_space": free, "nearest_obstacle_depth_m": obstacles["nearest_obstacle_depth_m"], "left_clearance_m": regions["left"]["clearance_m"], "centre_clearance_m": regions["centre"]["clearance_m"], "right_clearance_m": regions["right"]["clearance_m"], "recommended_direction": recommended, "inference_time_ms": inference_ms, "processing_time_ms": (time.perf_counter() - started) * 1000}
