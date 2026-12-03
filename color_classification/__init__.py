"""Vehicle colour classification package (CPU HSV estimator + DeepStream SGIE interface)."""

from color_classification.base import (
    COLOR_CATEGORIES,
    BaseColorClassifier,
    ColorPrediction,
    extract_vehicle_crop,
)
from color_classification.deepstream_adapter import DeepStreamColorClassifierAdapter
from color_classification.hsv_classifier import HsvColorClassifier

__all__ = [
    "COLOR_CATEGORIES",
    "BaseColorClassifier",
    "ColorPrediction",
    "extract_vehicle_crop",
    "HsvColorClassifier",
    "DeepStreamColorClassifierAdapter",
]
