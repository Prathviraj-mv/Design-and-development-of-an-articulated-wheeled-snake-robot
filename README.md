# Snake Robot: Vision and Reconstruction

This final-year project explores how a wheeled snake robot can use a single camera to estimate depth, detect obstacles and track motion. A separate workflow reconstructs 3D scenes from phone video.

## Physical prototype

| Assembled robot | Camera and wheel assembly |
| :---: | :---: |
| ![Overhead view of the assembled snake robot bent into a V](IMAGES/assmebled.jpg) | ![Side view of the camera mount, wiring and wheels](IMAGES/WhatsApp%20Image%202026-12-07%20at%2020.27.04.jpeg) |
| **On uneven stones** | **On a slope** |
| ![Robot body bending across uneven paving stones](IMAGES/rock.jpg) | ![Front wheels resting on a rock with the rear of the robot on grass](IMAGES/steep%20angle.jpg) |

[Straight configuration](IMAGES/straight%20view.png) · [Curled configuration](IMAGES/curled%20view.png) · [Dimensioned drawing](IMAGES/dimensional%20view.png)

## Project layout

| Path | Purpose |
| --- | --- |
| `perception/` | Webcam capture, Depth Anything V2 metric depth, filtering, obstacle detection and live dashboards. |
| `neuromorphic/` | Emulated brightness-change events, time surfaces, optical flow and tracking. |
| `depth_v3_reconstruction/` | Video sampling and Depth Anything 3-based point-cloud and mesh reconstruction. See its [README](depth_v3_reconstruction/README.md). |
| `IMAGES/` | Robot photos, design renders and example depth maps. |
| `Snake_Robot_Test_Results_2026-11-17/` | Indoor and outdoor test images, detections and depth maps. |
| `Paper/` | Wiring diagram, trial statistics, gait comparison and motion figures. |
| `PDF/` | Python scripts for serial control and depth model import checks. |
| `prosthetic-rehab-wokwi/` | Separate Wokwi project stored in the same workspace. |

The depth path is **camera → metric depth → depth filtering → obstacle regions / free space → display**. The event-vision path derives brightness-change events from ordinary webcam frames; it does not require or reproduce a physical event camera. The fused dashboard shows both streams.

## Download the workspace

Install [Git LFS](https://git-lfs.com/) before cloning. The V2 checkpoint, upstream demo clips, some figures and 3D assets use LFS. To fetch them in an existing clone, run `git lfs install` and `git lfs pull` from the repository root.

## Setup: live vision

Use Python 3.10 or newer, a webcam and a desktop session for OpenCV windows. A CUDA-capable GPU can speed up depth inference; CPU is supported but may be slow. From the project root in PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install numpy opencv-python torch torchvision
python -m pip install -r Depth-Anything-V2\requirements.txt
```

The workspace includes Depth Anything V2 and the **Metric Depth VKITTI ViT-B** checkpoint. After fetching the LFS files, check for the checkpoint at this path.

```text
Depth-Anything-V2/metric_depth/checkpoints/depth_anything_v2_metric_vkitti_vitb.pth
```

The neuromorphic-only demo needs only NumPy and OpenCV.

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

The [reconstruction guide](depth_v3_reconstruction/README.md) covers installation, video input, options and outputs. The [sample reconstruction](depth_v3_reconstruction/output/test) includes frames, a point cloud and meshes. Supply your own video to run the workflow. The DA3 model downloads separately.

![Point cloud of a rock and surrounding grass reconstructed from phone video](IMAGES/point%20cloud.png)

## Repository notes

Personal documents, drafts, raw project recordings and temporary working files are kept local.

The bundled DA3 snapshot omits an unavailable README preview image and the [upstream CLI guide](https://github.com/ByteDance-Seed/Depth-Anything-3/blob/3d835ec1a5802d64a8b8b15f817a1ab54809bfe4/docs/CLI.md). Neither is required for inference.

The source snapshots include local changes to [Depth Anything V2](https://github.com/DepthAnything/Depth-Anything-V2/tree/a561b849ebae10a6f5ef49e26c83cbbcd36c71bf) and [Depth Anything 3](https://github.com/ByteDance-Seed/Depth-Anything-3/tree/3d835ec1a5802d64a8b8b15f817a1ab54809bfe4). Each upstream project has its own license and model terms.
