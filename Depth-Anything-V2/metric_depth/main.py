
import os
import torch
import numpy as np

from depth_anything_v2.dpt import DepthAnythingV2

# -----------------------------------------
# CONFIGURATION
# -----------------------------------------

DEVICE = "cuda"
ENCODER = "vitb"
MAX_DEPTH = 80
INPUT_SIZE = 384

CHECKPOINT = os.path.join(
    "checkpoints",
    "depth_anything_v2_metric_vkitti_vitb.pth"
)

# -----------------------------------------
# CHECK GPU
# -----------------------------------------

assert torch.cuda.is_available(), "CUDA is unavailable!"

print("GPU:", torch.cuda.get_device_name(0))

# -----------------------------------------
# MODEL CONFIGURATION
# -----------------------------------------

model_configs = {
    "vitb": {
        "encoder": "vitb",
        "features": 128,
        "out_channels": [96, 192, 384, 768]
    }
}

# -----------------------------------------
# LOAD MODEL
# -----------------------------------------

print("\nLoading Metric ViT-B...")

assert os.path.isfile(CHECKPOINT), "Checkpoint not found!"

model = DepthAnythingV2(
    **model_configs[ENCODER],
    max_depth=MAX_DEPTH
)

checkpoint = torch.load(
    CHECKPOINT,
    map_location="cpu",
    weights_only=True
)

model.load_state_dict(checkpoint)

model = model.to(DEVICE).eval()

print("Model loaded successfully!")

# -----------------------------------------
# TEST INFERENCE
# -----------------------------------------

print("\nTesting depth inference...")

dummy_image = np.random.randint(
    0, 256,
    (480, 640, 3),
    dtype=np.uint8
)

with torch.inference_mode():

    with torch.autocast(
        device_type="cuda",
        dtype=torch.float16
    ):

        depth = model.infer_image(
            dummy_image,
            input_size=INPUT_SIZE
        )

torch.cuda.synchronize()

# -----------------------------------------
# RESULTS
# -----------------------------------------

print("\n========== RESULTS ==========")

print("Depth shape:", depth.shape)
print("Minimum depth:", float(depth.min()), "m")
print("Maximum depth:", float(depth.max()), "m")
print("Mean depth:", float(depth.mean()), "m")

print(
    "GPU memory allocated:",
    round(torch.cuda.memory_allocated() / 1024**2, 2),
    "MB"
)

print("\nDEPTH ANYTHING V2 INFERENCE SUCCESSFUL!")
