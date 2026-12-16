# Snake Robot: Vision and Reconstruction

This final-year project explores how a snake robot can use a single camera to estimate depth, detect obstacles and track motion. A separate workflow reconstructs 3D scenes from phone video. The prototypes focus on perception and leave robot control to a separate system.

![Snake robot design in a straight configuration](IMAGES/straight%20view.png)
*Snake robot design, straight configuration.*

![Example reconstructed point cloud](IMAGES/point%20cloud.png)
*Example point-cloud visualization.*

## Project layout

| Path | Purpose |
| --- | --- |
| `perception/` | Webcam capture, Depth Anything V2 metric depth, filtering, obstacle detection and live dashboards. |
| `neuromorphic/` | Emulated brightness-change events, time surfaces, optical flow and tracking. |
| `depth_v3_reconstruction/` | Video sampling and Depth Anything 3-based point-cloud and mesh reconstruction. See its [README](depth_v3_reconstruction/README.md). |
| `IMAGES/` | Project illustrations and example images. |

The depth path is **camera → metric depth → depth filtering → obstacle regions / free space → display**. The event-vision path derives brightness-change events from ordinary webcam frames; it does not require or reproduce a physical event camera. The fused dashboard shows both streams.

## Setup: live vision

Use Python 3.10 or newer, a webcam and a desktop session for OpenCV windows. A CUDA-capable GPU can speed up depth inference; CPU is supported but may be slow. From the project root in PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install numpy opencv-python torch torchvision
git clone https://github.com/DepthAnything/Depth-Anything-V2.git Depth-Anything-V2
python -m pip install -r Depth-Anything-V2\requirements.txt
```

If `Depth-Anything-V2/` already exists, keep the existing checkout instead of cloning again. Install a suitable PyTorch build for your system if GPU support is needed. Download the **Metric Depth VKITTI ViT-B** checkpoint using the [upstream instructions](https://github.com/DepthAnything/Depth-Anything-V2/tree/main/metric_depth) and place it at:

```text
Depth-Anything-V2/metric_depth/checkpoints/depth_anything_v2_metric_vkitti_vitb.pth
```

The upstream checkout and model weights are ignored by Git. The neuromorphic-only demo needs NumPy and OpenCV, but not the depth model.

## Run

```powershell
# Depth, obstacle detection and free-space view
python -m perception.run_perception --camera 0

# Emulated event vision and motion tracking
python -m neuromorphic.run_neuromorphic --camera 0

# Combined depth and event-vision dashboard
python -m perception.run_fused_vision --camera 0
```

Change the camera index if needed; the scripts default to `1`. Press `Q` or `Esc` to quit. In the perception view, `S` saves images and `V` starts or stops video recording under `depth_output/perception_captures/`. Run any command with `--help` for its options. Depth values are model estimates and should be validated in the intended environment before using them for navigation.

## 3D reconstruction

The separate [reconstruction guide](depth_v3_reconstruction/README.md) covers installation of Depth Anything 3, video input, options and outputs. Model downloads, video inputs and generated reconstruction files are not included in the repository.

## Repository notes

The repository includes the Python source, setup guides, design renders and example reconstructions. Raw camera footage, project reports, test archives, model weights, upstream checkouts and generated output stay local.

Depth Anything V2 and V3 are third-party projects; consult their repositories for their respective licenses, model terms and installation details. No project-wide license has been specified here.
