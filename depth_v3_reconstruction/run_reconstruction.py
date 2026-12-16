"""Click-to-run full-frame phone-video reconstruction with Depth Anything 3."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import torch

from reconstruction import export_reconstruction, load_da3
from video_preparation import discover_video, prepare_video


def main() -> None:
    root = Path(__file__).resolve().parent
    project_root = root.parent
    default_da3_repo = project_root / "external" / "Depth-Anything-3"
    default_device = "cuda" if torch.cuda.is_available() else "cpu"
    parser = argparse.ArgumentParser(description="Reconstruct a full-frame phone video with Depth Anything 3")
    # All defaults are intentionally usable from PyCharm's green Run button.
    parser.add_argument("--video", type=Path, help="Optional path; otherwise uses the one video in input_videos")
    parser.add_argument("--da3-repo", type=Path, default=default_da3_repo, help="Official DA3 checkout")
    parser.add_argument("--model", default="depth-anything/DA3-SMALL", help="DA3 model ID or local model directory")
    parser.add_argument("--device", default=default_device, choices=("cuda", "cpu"))
    parser.add_argument("--sample-fps", type=float, default=5.0)
    parser.add_argument("--max-frames", type=int, default=12,
                        help="Evenly distributed DA3 views; lower this if CUDA runs out of memory")
    parser.add_argument("--process-resolution", type=int, default=384,
                        help="DA3 maximum processing dimension; lower this if CUDA runs out of memory")
    parser.add_argument("--minimum-sharpness", type=float, default=35.0)
    parser.add_argument("--point-stride", type=int, default=1, help="Use every Nth depth pixel")
    parser.add_argument("--confidence-minimum", type=float, default=.45,
                        help="Reject less reliable depth pixels before fusion")
    parser.add_argument("--voxel-size-m", type=float, default=.003)
    parser.add_argument("--mesh-depth", type=int, default=9, help="Poisson mesh detail; higher gives more triangles")
    args = parser.parse_args()
    video = args.video or discover_video(root / "input_videos")
    output_dir = root / "output" / video.stem
    output_dir.mkdir(parents=True, exist_ok=True)
    print(f"Preparing {video.name} at full frame size (no crop) on {args.device.upper()}...")
    prepared = prepare_video(video, output_dir, args.sample_fps, args.minimum_sharpness, args.max_frames)
    if args.max_frames < 3:
        raise ValueError("--max-frames must be at least 3.")
    selected_frames = prepared.frame_paths
    print(f"Selected {len(selected_frames)} evenly distributed views from {len(prepared.frame_paths)} sharp frames. Loading DA3 model...")
    model = load_da3(args.da3_repo.resolve(), args.model, args.device)
    prediction = model.inference([str(path) for path in selected_frames], process_res=args.process_resolution,
                                 process_res_method="upper_bound_resize")
    cloud, mesh = export_reconstruction(prediction, output_dir, args.point_stride, args.confidence_minimum,
                                         args.voxel_size_m, selected_frames, args.mesh_depth)
    result = {"source_video": str(video), "processed_video": str(prepared.cropped_video), "frames": len(selected_frames),
              "point_cloud": str(cloud), "mesh": str(mesh) if mesh else None,
              "blender_coloured_mesh": str(output_dir / "mesh_colored.glb") if mesh else None,
              "crop_margin_per_side": 0.0}
    (output_dir / "reconstruction_metadata.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(f"Point cloud: {cloud}")
    print(f"Mesh: {mesh}" if mesh else "Mesh unavailable: cloud was too sparse or non-surface-like.")


if __name__ == "__main__":
    main()
