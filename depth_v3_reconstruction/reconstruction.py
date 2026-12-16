"""DA3 multi-view output to coloured Open3D point cloud and mesh."""
from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np


def load_da3(repo: Path, model: str, device: str) -> Any:
    """Load the official DA3 Python API from a separately installed checkout."""
    import sys
    if not repo.is_dir():
        raise FileNotFoundError(f"DA3 repository not found: {repo}. Follow depth_v3_reconstruction/README.md.")
    sys.path.insert(0, str(repo / "src"))
    try:
        import torch
        from depth_anything_3.api import DepthAnything3
    except ImportError as exc:
        raise ImportError("Could not import Depth Anything 3. Install the official DA3 repository first.") from exc
    return DepthAnything3.from_pretrained(model).to(torch.device(device))


def _points_from_frame(image: np.ndarray, depth: np.ndarray, confidence: np.ndarray, intrinsics: np.ndarray,
                       world_to_camera: np.ndarray, stride: int, confidence_minimum: float) -> tuple[np.ndarray, np.ndarray]:
    """Back-project one frame and transform it from camera into world coordinates."""
    height, width = depth.shape
    v, u = np.mgrid[0:height:stride, 0:width:stride]
    z = depth[::stride, ::stride]
    confidence = confidence[::stride, ::stride]
    valid = np.isfinite(z) & np.isfinite(confidence) & (z > 0) & (confidence >= confidence_minimum)
    if not valid.any():
        return np.empty((0, 3)), np.empty((0, 3))
    fx, fy, cx, cy = intrinsics[0, 0], intrinsics[1, 1], intrinsics[0, 2], intrinsics[1, 2]
    local = np.column_stack(((u[valid] - cx) * z[valid] / fx, (v[valid] - cy) * z[valid] / fy, z[valid]))
    world_to_camera_4x4 = np.eye(4)
    world_to_camera_4x4[:3, :4] = world_to_camera
    camera_to_world = np.linalg.inv(world_to_camera_4x4)
    points = (camera_to_world[:3, :3] @ local.T).T + camera_to_world[:3, 3]
    # ``image`` is BGR from the original, full-resolution phone-video frame.
    # It is resized only to match DA3's predicted depth resolution, preserving
    # the video colours rather than using a colourised depth representation.
    colours = image[::stride, ::stride][valid][:, ::-1].astype(np.float64) / 255.0
    return points, colours


def prediction_to_cloud(prediction: Any, stride: int = 4, confidence_minimum: float = .25,
                        source_frame_paths: list[Path] | None = None) -> Any:
    """Convert one DA3 multi-view prediction into a coloured local cloud."""
    try:
        import open3d as o3d
    except ImportError as exc:
        raise ImportError("Open3D is required. Run: python -m pip install open3d") from exc
    all_points, all_colours = [], []
    prediction_items = zip(prediction.processed_images, prediction.depth, prediction.conf,
                           prediction.intrinsics, prediction.extrinsics)
    for index, (processed_image, depth, confidence, intrinsics, extrinsics) in enumerate(prediction_items):
        if source_frame_paths is None:
            # DA3's processed image is RGB, while this function expects BGR.
            colour_image = processed_image[:, :, ::-1]
        else:
            import cv2
            colour_image = cv2.imread(str(source_frame_paths[index]), cv2.IMREAD_COLOR)
            if colour_image is None:
                raise RuntimeError(f"Unable to read source-colour frame: {source_frame_paths[index]}")
            colour_image = cv2.resize(colour_image, (depth.shape[1], depth.shape[0]), interpolation=cv2.INTER_AREA)
        points, colours = _points_from_frame(colour_image, depth, confidence, intrinsics, extrinsics, stride, confidence_minimum)
        if len(points):
            all_points.append(points); all_colours.append(colours)
    if not all_points:
        raise RuntimeError("DA3 returned no valid geometry after confidence/depth filtering.")
    cloud = o3d.geometry.PointCloud()
    cloud.points = o3d.utility.Vector3dVector(np.vstack(all_points))
    cloud.colors = o3d.utility.Vector3dVector(np.vstack(all_colours))
    return cloud


def export_cloud_and_mesh(cloud: Any, output_dir: Path, voxel_size_m: float = .01,
                          mesh_depth: int = 8) -> tuple[Path, Path | None]:
    """Denoise a global coloured cloud, then write PLY, mesh PLY, and GLB."""
    import open3d as o3d
    cloud = cloud.voxel_down_sample(voxel_size_m)
    cloud, _ = cloud.remove_statistical_outlier(nb_neighbors=20, std_ratio=2.0)
    cloud_path = output_dir / "point_cloud.ply"
    o3d.io.write_point_cloud(str(cloud_path), cloud)
    mesh_path: Path | None = None
    if len(cloud.points) >= 500:
        try:
            cloud.estimate_normals(search_param=o3d.geometry.KDTreeSearchParamHybrid(radius=voxel_size_m * 4, max_nn=30))
            cloud.orient_normals_consistent_tangent_plane(20)
            mesh, densities = o3d.geometry.TriangleMesh.create_from_point_cloud_poisson(cloud, depth=mesh_depth)
            densities = np.asarray(densities)
            mesh.remove_vertices_by_mask(densities < np.quantile(densities, .03))
            mesh.compute_vertex_normals()
            # Poisson reconstruction supplies geometry but not texture. Paint
            # each mesh vertex with the colour of its nearest original-video
            # point so Blender/PLY viewers show the source video colours.
            from scipy.spatial import cKDTree
            cloud_colours = np.asarray(cloud.colors)
            _, nearest = cKDTree(np.asarray(cloud.points)).query(np.asarray(mesh.vertices), k=1, workers=-1)
            mesh_colours = cloud_colours[nearest]
            mesh.vertex_colors = o3d.utility.Vector3dVector(mesh_colours)
            mesh_path = output_dir / "mesh.ply"
            o3d.io.write_triangle_mesh(str(mesh_path), mesh)
            # GLB carries a standard vertex-colour material. Blender displays
            # this directly, unlike some PLY import configurations that leave
            # colour attributes unconnected and appear black.
            import trimesh
            blender_mesh = trimesh.Trimesh(
                vertices=np.asarray(mesh.vertices),
                faces=np.asarray(mesh.triangles),
                vertex_colors=np.clip(mesh_colours * 255.0, 0, 255).astype(np.uint8),
                process=False,
            )
            blender_mesh.export(output_dir / "mesh_colored.glb")
        except RuntimeError:
            # A sparse/planar capture can validly produce a point cloud without a sensible mesh.
            mesh_path = None
    return cloud_path, mesh_path


def export_reconstruction(prediction: Any, output_dir: Path, stride: int = 4, confidence_minimum: float = .25,
                          voxel_size_m: float = .01, source_frame_paths: list[Path] | None = None,
                          mesh_depth: int = 8) -> tuple[Path, Path | None]:
    """Export a single DA3 prediction as a coloured point cloud and mesh."""
    cloud = prediction_to_cloud(prediction, stride, confidence_minimum, source_frame_paths)
    return export_cloud_and_mesh(cloud, output_dir, voxel_size_m, mesh_depth)
