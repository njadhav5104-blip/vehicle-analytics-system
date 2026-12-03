"""DeepStream secondary `nvinfer` classifier interface (integrated in Phase 8)."""

from typing import Any

import numpy as np

from color_classification.base import (
    COLOR_CATEGORIES,
    BaseColorClassifier,
    ColorPrediction,
)


class DeepStreamColorClassifierAdapter(BaseColorClassifier):
    """Adapter contract for NVIDIA DeepStream secondary colour `nvinfer` (SGIE).

    Parses DeepStream `NvDsClassifierMeta` label/probability outputs into the
    project's canonical `ColorPrediction` schema.
    """

    def __init__(self, label_map: dict[str, str] | None = None) -> None:
        self._label_map = {k.lower(): v.lower() for k, v in (label_map or {}).items()}

    @property
    def classifier_name(self) -> str:
        return "nvidia-deepstream-sgie-color"

    def parse_secondary_nvinfer_meta(
        self, classifier_meta: dict[str, Any]
    ) -> ColorPrediction:
        """Normalize secondary `nvinfer` classifier output into `ColorPrediction`."""
        raw_label = str(classifier_meta.get("label", "unknown")).strip().lower()
        mapped = self._label_map.get(raw_label, raw_label)
        if mapped not in COLOR_CATEGORIES:
            mapped = "unknown"

        confidence = float(classifier_meta.get("confidence", 0.0))
        confidence = max(0.0, min(1.0, confidence))
        raw_scores = classifier_meta.get("scores") or {}
        scores = {
            str(k).lower(): float(v)
            for k, v in raw_scores.items()
            if str(k).lower() in COLOR_CATEGORIES
        }
        return ColorPrediction(color=mapped, confidence=confidence, scores=scores)

    def classify_crop(self, crop_bgr: np.ndarray) -> ColorPrediction:
        raise RuntimeError(
            "DeepStreamColorClassifierAdapter.classify_crop() requires NVIDIA "
            "DeepStream secondary nvinfer on Linux GPU hardware."
        )
