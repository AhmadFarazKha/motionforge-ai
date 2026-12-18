"""MotionForge AI — camera-choreography compiler for AI video."""
from .compiler import compile_shot_list
from .models import Shot, CameraKeyframe
__version__ = "1.0.0"
__all__ = ["compile_shot_list", "Shot", "CameraKeyframe", "__version__"]
