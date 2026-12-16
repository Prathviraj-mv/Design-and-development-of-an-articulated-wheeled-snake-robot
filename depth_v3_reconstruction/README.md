# Phone-video 3D reconstruction

This workflow samples sharp, full-frame views from a video, runs Depth Anything 3, and exports a coloured point cloud and, when possible, a mesh. Reconstruction is estimated geometry, not a surveyed scan.

## Setup

From the project root, activate your Python environment and install the official Depth Anything 3 checkout and this workflow's dependencies:

```powershell
git clone https://github.com/ByteDance-Seed/Depth-Anything-3 external\Depth-Anything-3
python -m pip install -e external\Depth-Anything-3
python -m pip install -r depth_v3_reconstruction\requirements.txt
```

Skip cloning if the checkout already exists. The default model is `depth-anything/DA3-SMALL`; its weights must be available locally or downloadable through Hugging Face. Refer to the [upstream project](https://github.com/ByteDance-Seed/Depth-Anything-3) for model access and environment requirements.

## Run

Place exactly one `.mp4`, `.mov`, `.avi`, or `.mkv` file in `depth_v3_reconstruction/input_videos/`, then run from the project root:

```powershell
python depth_v3_reconstruction\run_reconstruction.py
```

Alternatively supply a video path with `--video path\to\video.mp4`. Use `--help` to see options. Defaults select up to 12 views at a processing resolution of 384; reduce `--max-frames` or `--process-resolution` if GPU memory is insufficient. CUDA is selected when available, otherwise CPU.

Results are written under `depth_v3_reconstruction/output/<video-name>/`, including sampled frames, `point_cloud.ply`, `reconstruction_metadata.json`, and a mesh when sufficient geometry is available. Inputs and outputs are ignored by Git. For better results, move slowly around a stationary object with overlapping views, stable lighting and minimal motion blur.
