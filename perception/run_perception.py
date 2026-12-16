"""Run the live perception pipeline from the project root.

    python perception\run_perception.py --camera 0
Usage:
    python -m perception.run_perception
"""
from __future__ import annotations

import argparse
from datetime import datetime
from pathlib import Path
import sys

import cv2
import numpy as np

if __package__ in (None, ""):
    # Support: python perception/run_perception.py
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from perception.camera import Camera
    from perception.depth_visualizer import DepthVisualizer
    from perception.perception_manager import PerceptionManager
else:
    # Support: python -m perception.run_perception
    from .camera import Camera
    from .depth_visualizer import DepthVisualizer
    from .perception_manager import PerceptionManager


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Live Depth Anything V2 snake-robot perception")
    parser.add_argument("--camera", type=int, default=1, help="USB webcam index (usually 1; laptop camera is often 0)")
    parser.add_argument("--width", type=int, default=640)
    parser.add_argument("--height", type=int, default=480)
    parser.add_argument("--input-size", type=int, default=384, help="Depth-model inference resolution")
    parser.add_argument("--obstacle-distance", type=float, default=1.5, help="Obstacle threshold in metres")
    parser.add_argument("--min-obstacle-area", type=int, default=25, help="Smallest accepted obstacle region in pixels")
    parser.add_argument("--morphology-kernel", type=int, default=3, help="Odd morphology kernel; use 1 to disable cleanup")
    parser.add_argument("--max-display-depth", type=float, default=10.0, help="Fixed display range in metres")
    parser.add_argument("--colormap", choices=("TURBO", "JET", "INFERNO", "VIRIDIS", "PLASMA", "MAGMA"), default="TURBO")
    parser.add_argument("--video-fps", type=float, default=15.0, help="Recorded video frame rate")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if args.morphology_kernel < 1 or args.morphology_kernel % 2 == 0:
        raise ValueError("--morphology-kernel must be a positive odd number.")
    camera = Camera(index=args.camera, width=args.width, height=args.height)
    manager = PerceptionManager(camera=camera)
    manager.estimator.input_size = args.input_size
    manager.obstacle_detector.threshold_m = args.obstacle_distance
    manager.obstacle_detector.min_area_pixels = args.min_obstacle_area
    manager.obstacle_detector.morphology_kernel = args.morphology_kernel
    visualizer = DepthVisualizer(args.colormap, max_depth_m=args.max_display_depth)
    output_dir = Path(__file__).resolve().parents[1] / "depth_output" / "perception_captures"
    video_writer: cv2.VideoWriter | None = None
    video_path: Path | None = None
    manager.initialize()
    print("Live perception started. S=save images, V=start/stop video, Q/Esc=quit.")

    try:
        while True:
            result = manager.process()
            frame = result["original_frame"].copy()
            depth_view = visualizer.with_legend(result["filtered_depth"])
            # Render obstacles over the camera feed. A raw binary mask is black
            # whenever the scene is clear, which makes it impossible to relate
            # a detection to the physical scene.
            binary_mask = result["obstacle_mask"] > 0
            mask = cv2.convertScaleAbs(frame, alpha=0.45, beta=0)
            mask[binary_mask] = (0, 0, 255)
            h, w = mask.shape[:2]
            for x in (w // 3, 2 * w // 3):
                cv2.line(mask, (x, 0), (x, h), (255, 255, 255), 1)
            region_data = result["obstacles"]["regions"]
            for name, x in (("left", w // 6), ("centre", w // 2), ("right", 5 * w // 6)):
                details = region_data[name]
                distance = details["nearest_depth_m"]
                label = f"{name.upper()}: {distance:.2f}m" if np.isfinite(distance) else f"{name.upper()}: clear"
                cv2.putText(mask, label, (x - 55, 24), cv2.FONT_HERSHEY_SIMPLEX, .43, (255, 255, 255), 1, cv2.LINE_AA)
            contours, _ = cv2.findContours(result["obstacle_mask"], cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            cv2.drawContours(mask, contours, -1, (0, 255, 255), 2)
            any_obstacle = bool(binary_mask.any())
            status = "OBSTACLE DETECTED" if any_obstacle else "CLEAR (no obstacle in threshold)"
            color = (0, 0, 255) if any_obstacle else (0, 220, 0)
            cv2.putText(mask, status, (12, h - 36), cv2.FONT_HERSHEY_SIMPLEX, .62, color, 2, cv2.LINE_AA)
            valid_depth = result["filtered_depth"][np.isfinite(result["filtered_depth"])]
            if valid_depth.size:
                depth_range = f"Depth: {valid_depth.min():.2f}-{valid_depth.max():.2f} m"
                candidates = int((valid_depth <= args.obstacle_distance).sum())
                diagnostic = f"{depth_range} | candidates: {candidates} | red = accepted obstacle"
            else:
                diagnostic = "Depth: no valid pixels"
            cv2.putText(mask, diagnostic, (12, h - 12), cv2.FONT_HERSHEY_SIMPLEX, .42, (230, 230, 230), 1, cv2.LINE_AA)

            nearest = result["nearest_obstacle_depth_m"]
            nearest_text = "none" if not np.isfinite(nearest) else f"{nearest:.2f} m"
            text = [
                f"Inference: {result['inference_time_ms']:.0f} ms",
                f"Nearest obstacle: {nearest_text}",
                f"Advisory clearance: {result['recommended_direction'].upper()}",
                "Q / Esc: quit",
            ]
            for index, line in enumerate(text):
                cv2.putText(frame, line, (12, 28 + index * 27), cv2.FONT_HERSHEY_SIMPLEX, .65, (0, 255, 0), 2, cv2.LINE_AA)

            # Recording keeps all three perception outputs aligned in one file.
            depth_recording = visualizer.colorize(result["filtered_depth"])
            recording_frame = cv2.hconcat((frame, depth_recording, mask))
            if video_writer is not None:
                video_writer.write(recording_frame)
                cv2.putText(frame, "REC", (frame.shape[1] - 76, 30), cv2.FONT_HERSHEY_SIMPLEX, .75, (0, 0, 255), 2, cv2.LINE_AA)

            cv2.imshow("Snake Robot Perception | RGB", frame)
            cv2.imshow("Snake Robot Perception | Metric Depth", depth_view)
            cv2.imshow("Snake Robot Perception | Obstacles", mask)
            key = cv2.waitKey(1) & 0xFF
            if key in (ord("q"), 27):
                break
            if key == ord("s"):
                output_dir.mkdir(parents=True, exist_ok=True)
                stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                cv2.imwrite(str(output_dir / f"rgb_{stamp}.jpg"), frame)
                cv2.imwrite(str(output_dir / f"depth_{stamp}.png"), depth_view)
                cv2.imwrite(str(output_dir / f"obstacles_{stamp}.png"), mask)
                np.save(output_dir / f"depth_{stamp}.npy", result["filtered_depth"])
                print(f"Saved RGB, depth, obstacle images and raw depth: {output_dir}")
            if key == ord("v"):
                if video_writer is None:
                    output_dir.mkdir(parents=True, exist_ok=True)
                    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                    video_path = output_dir / f"perception_{stamp}.mp4"
                    video_writer = cv2.VideoWriter(str(video_path), cv2.VideoWriter_fourcc(*"mp4v"), args.video_fps,
                                                   (recording_frame.shape[1], recording_frame.shape[0]))
                    if not video_writer.isOpened():
                        video_writer.release()
                        video_writer = None
                        video_path = None
                        print("Could not start MP4 video writer.")
                    else:
                        print(f"Video recording started: {video_path}")
                else:
                    video_writer.release()
                    video_writer = None
                    print(f"Video saved: {video_path}")
                    video_path = None
    finally:
        if video_writer is not None:
            video_writer.release()
            print(f"Video saved: {video_path}")
        manager.shutdown()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
