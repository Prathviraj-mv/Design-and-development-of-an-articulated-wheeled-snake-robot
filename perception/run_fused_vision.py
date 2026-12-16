"""One-window Depth Anything V2 + neuromorphic vision dashboard.

Run from the project root:
    python -m perception.run_fused_vision
"""
from __future__ import annotations

import argparse
from pathlib import Path
import sys
import time
from threading import Condition, Lock, Thread

import cv2
import numpy as np

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from perception.camera import Camera
    from perception.depth_estimator import DepthEstimator
    from perception.depth_filter import DepthFilter
    from perception.depth_visualizer import DepthVisualizer
else:
    from .camera import Camera
    from .depth_estimator import DepthEstimator
    from .depth_filter import DepthFilter
    from .depth_visualizer import DepthVisualizer

from neuromorphic.event_generator import EventGenerator
from neuromorphic.event_visualizer import EventVisualizer
from neuromorphic.neuromorphic_manager import NeuromorphicManager


def _label(image, label: str) -> None:
    cv2.rectangle(image, (0, 0), (240, 34), (0, 0, 0), -1)
    cv2.putText(image, label, (10, 24), cv2.FONT_HERSHEY_SIMPLEX, .7, (255, 255, 255), 2, cv2.LINE_AA)


class _AsyncDepthWorker:
    """Keep only the newest camera frame and infer depth outside the UI loop."""
    def __init__(self, estimator: DepthEstimator, depth_filter: DepthFilter) -> None:
        self._estimator, self._filter = estimator, depth_filter
        self._condition = Condition()
        self._result_lock = Lock()
        self._pending = None
        self._result = None
        self._stopping = False
        self._thread = Thread(target=self._run, name="depth-inference", daemon=True)
        self._thread.start()

    def submit(self, frame: np.ndarray, timestamp: float) -> None:
        with self._condition:
            self._pending = (frame, timestamp)  # Replace stale work; never build a queue.
            self._condition.notify()

    def latest(self):
        with self._result_lock:
            return self._result

    def close(self) -> None:
        with self._condition:
            self._stopping = True
            self._condition.notify()
        self._thread.join(timeout=5)

    def _run(self) -> None:
        while True:
            with self._condition:
                while self._pending is None and not self._stopping:
                    self._condition.wait()
                if self._stopping:
                    return
                frame, timestamp = self._pending
                self._pending = None
            try:
                raw, inference_ms = self._estimator.estimate(frame)
                result = (self._filter.apply(raw), inference_ms, timestamp)
                with self._result_lock:
                    self._result = result
            except Exception as exc:  # Keep the dashboard alive and surface the fault.
                print(f"Depth worker error: {exc}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Fused metric-depth and neuromorphic USB-webcam dashboard")
    parser.add_argument("--camera", type=int, default=1, help="USB webcam index (usually 1; laptop camera is often 0)")
    parser.add_argument("--input-size", type=int, default=280, help="Smaller values increase depth speed")
    parser.add_argument("--depth-stride", type=int, default=1, help="Submit depth every N frames; worker automatically discards stale frames")
    parser.add_argument("--event-stride", type=int, default=3, help="Update event processing every N frames; RGB remains live")
    parser.add_argument("--max-events", type=int, default=1_200, help="Maximum events processed per event update")
    parser.add_argument("--max-display-depth", type=float, default=10.0)
    parser.add_argument("--event-threshold", type=float, default=.28)
    parser.add_argument("--refractory-ms", type=float, default=20.0)
    parser.add_argument("--mirror", action=argparse.BooleanOptionalAction, default=True,
                        help="Mirror all four panels horizontally (default: enabled)")
    args = parser.parse_args()
    if args.depth_stride < 1 or args.event_stride < 1 or args.max_events < 1:
        raise ValueError("--depth-stride, --event-stride, and --max-events must be positive.")

    camera = Camera(index=args.camera)
    estimator = DepthEstimator(input_size=args.input_size)
    depth_filter = DepthFilter()
    depth_worker = _AsyncDepthWorker(estimator, depth_filter)
    depth_view = DepthVisualizer("TURBO", max_depth_m=args.max_display_depth)
    # Event processing is CPU based. Bound its work so activity cannot stall the dashboard.
    neuro = NeuromorphicManager(camera=camera, generator=EventGenerator(args.event_threshold, args.refractory_ms, max_events_per_frame=args.max_events))
    camera.open()
    fps, previous_time = 0.0, time.perf_counter()
    frame_number = 0
    inference_ms = 0.0
    depth_timestamp = None
    event_result = None
    window_name = "Snake Robot | Fused Depth + Neuromorphic Vision"
    cv2.namedWindow(window_name, cv2.WINDOW_NORMAL)
    # 2×2 dashboard: 1.2 × 1280 wide and 0.8 × 960 high.
    cv2.resizeWindow(window_name, 1536, 768)
    print("Fused vision started. Q or Esc quits. Depth runs on CUDA when available.")

    try:
        while True:
            captured = camera.read()
            frame, timestamp = captured.image, captured.timestamp
            if args.mirror:
                frame = cv2.flip(frame, 1)
            if frame_number % args.depth_stride == 0:
                depth_worker.submit(frame, timestamp)
            depth_result = depth_worker.latest()
            if depth_result is None:
                filtered_depth = np.full(frame.shape[:2], np.nan, dtype=np.float32)
            else:
                filtered_depth, inference_ms, depth_timestamp = depth_result
            if event_result is None or frame_number % args.event_stride == 0:
                event_result = neuro.process(frame, timestamp)

            normal = frame.copy()
            depth = depth_view.colorize(filtered_depth)
            # Keep the dashboard's event view crisp: only denoised, accepted
            # ON/OFF event pixels are rendered. The time surface is retained
            # internally as the optical-flow input, not shown as a blur.
            neuromorphic = EventVisualizer.render_events(frame.shape[:2], event_result["events"])
            flow_background = EventVisualizer.render_surface(event_result["time_surface"])
            flow = EventVisualizer.render_flow(event_result["optical_flow"][0] if event_result["optical_flow"] else None, flow_background)

            now = time.perf_counter()
            instantaneous = 1.0 / max(now - previous_time, 1e-6)
            previous_time = now
            fps = instantaneous if fps == 0 else .9 * fps + .1 * instantaneous
            _label(normal, f"RGB | {fps:.1f} FPS")
            depth_age_ms = 0.0 if depth_timestamp is None else (timestamp - depth_timestamp) * 1000
            _label(depth, f"Metric depth | {inference_ms:.0f} ms | age {depth_age_ms:.0f} ms")
            event_age = frame_number % args.event_stride
            _label(neuromorphic, f"Neuromorphic | {len(event_result['events'])} clean events | age {event_age}")
            _label(flow, "Event optical flow | green = motion")
            top = cv2.hconcat((normal, depth))
            bottom = cv2.hconcat((neuromorphic, flow))
            dashboard = cv2.vconcat((top, bottom))
            # Use a non-proportional preview to keep all four panels on screen:
            # 20% wider, 20% shorter than the native 1280×960 dashboard.
            dashboard = cv2.resize(dashboard, (1536, 768), interpolation=cv2.INTER_AREA)
            cv2.imshow(window_name, dashboard)
            frame_number += 1
            if cv2.waitKey(1) & 0xFF in (ord("q"), 27):
                break
    finally:
        camera.release()
        depth_worker.close()
        neuro.shutdown()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
