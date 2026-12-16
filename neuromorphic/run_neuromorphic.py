"""Live USB-webcam neuromorphic-vision demo.
python neuromorphic\run_neuromorphic.py --camera 0
Run: python -m neuromorphic.run_neuromorphic
"""
from __future__ import annotations
import argparse
from pathlib import Path
import sys
import time
import cv2

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from neuromorphic.event_generator import EventGenerator
    from neuromorphic.event_visualizer import EventVisualizer
    from neuromorphic.neuromorphic_manager import NeuromorphicManager
    from perception.camera import Camera
else:
    from .event_generator import EventGenerator
    from .event_visualizer import EventVisualizer
    from .neuromorphic_manager import NeuromorphicManager
    from perception.camera import Camera

def main() -> None:
    parser = argparse.ArgumentParser(description="USB-webcam emulated neuromorphic vision")
    parser.add_argument("--camera", type=int, default=1, help="USB webcam index (usually 1; laptop camera is often 0)")
    parser.add_argument("--threshold", type=float, default=.28, help="Log-intensity event threshold; higher is less sensitive")
    parser.add_argument("--refractory-ms", type=float, default=20.0, help="Minimum time between same-pixel events")
    parser.add_argument("--mirror", action=argparse.BooleanOptionalAction, default=True,
                        help="Mirror all panels horizontally (default: enabled)")
    args = parser.parse_args()
    manager = NeuromorphicManager(Camera(index=args.camera), EventGenerator(args.threshold, args.refractory_ms))
    manager.initialize(); print("Neuromorphic vision started. Move the camera/object. Q or Esc quits.")
    window_name = "Snake Robot | Neuromorphic Vision"
    cv2.namedWindow(window_name, cv2.WINDOW_NORMAL)
    # Same dashboard geometry as before: 20% wider and 20% shorter.
    cv2.resizeWindow(window_name, 1536, 768)
    fps, previous_time = 0.0, time.perf_counter()
    try:
        while True:
            captured = manager.camera.read()
            frame = cv2.flip(captured.image, 1) if args.mirror else captured.image
            result = manager.process(frame, captured.timestamp)
            events = EventVisualizer.render_events(result["frame"].shape[:2], result["events"])
            surface = EventVisualizer.render_surface(result["time_surface"])
            flow_view = EventVisualizer.render_flow(result["optical_flow"][0] if result["optical_flow"] else None, surface)
            tracked_view = result["frame"].copy()
            for track in result["tracks"]:
                x, y, width, height = track["bbox"]
                colour = (0, 0, 255) if track["is_moving"] else (0, 255, 255)
                cv2.rectangle(tracked_view, (x, y), (x + width, y + height), colour, 2)
                cv2.putText(tracked_view, f"ID {track['id']} | {track['speed_px_s']:.0f}px/s", (x, max(18, y - 6)), cv2.FONT_HERSHEY_SIMPLEX, .48, colour, 2)
            now = time.perf_counter(); instant_fps = 1.0 / max(now - previous_time, 1e-6); previous_time = now
            fps = instant_fps if fps == 0 else .9 * fps + .1 * instant_fps
            labels = ((tracked_view, f"RGB + tracks | {fps:.1f} FPS"),
                      (events, f"Clean events | {len(result['events'])}"),
                      (surface, "Event time surface"),
                      (flow_view, "Event optical flow | green = motion"))
            for image, label in labels:
                cv2.rectangle(image, (0, 0), (310, 34), (0, 0, 0), -1)
                cv2.putText(image, label, (10, 24), cv2.FONT_HERSHEY_SIMPLEX, .62, (255, 255, 255), 2, cv2.LINE_AA)
            dashboard = cv2.vconcat((cv2.hconcat((tracked_view, events)), cv2.hconcat((surface, flow_view))))
            dashboard = cv2.resize(dashboard, (1536, 768), interpolation=cv2.INTER_AREA)
            cv2.imshow(window_name, dashboard)
            if cv2.waitKey(1) & 0xFF in (ord("q"), 27): break
    finally:
        manager.shutdown(); cv2.destroyAllWindows()

if __name__ == "__main__":
    main()
