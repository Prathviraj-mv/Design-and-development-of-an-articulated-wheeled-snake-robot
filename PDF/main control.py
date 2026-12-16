import os
import sys

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

METRIC_DIR = os.path.join(
    BASE_DIR,
    "Depth-Anything-V2",
    "metric_depth"
)

sys.path.insert(0, METRIC_DIR)

from depth_anything_v2.dpt import DepthAnythingV2

print("Depth Anything V2 import successful!")