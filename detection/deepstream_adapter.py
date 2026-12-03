"""DeepStream integration interface for vehicle detection (implemented in Phase 8)."""

from typing import Any, Iterable

import numpy as np

from detection.base import COCO_VEHICLE_CLASS_MAP, BaseDetector, Detection, DetectionResult


class DeepStreamDetectorAdapter(BaseDetector):
    """Adapter contract bridging NVIDIA DeepStream primary `nvinfer` metadata
    into normalized `Detection` objects.

    On non-NVIDIA hosts (e.g., Windows Intel UHD), live `detect()` is unsupported;
    Phase 8 populates `parse_nvinfer_objects` inside the Ubuntu DeepStream pipeline.
    """

    def __init__(self, class_map: dict[int, str] | None = None) -> None:
        self._class_map = class_map or dict(COCO_VEHICLE_CLASS_MAP)

    @property
    def backend_name(self) -> str:
        return "nvidia-deepstream-nvinfer"

    def parse_nvinfer_objects(
        self,
        raw_objects: Iterable[dict[str, Any]],
        *,
        frame_width: int,
        frame_height: int,
        inference_ms: float = 0.0,
    ) -> DetectionResult:
        """Normalize structured metadata emitted by DeepStream `nvinfer` probes."""
        detections: list[Detection] = []
        for obj in raw_objects:
            class_id = int(obj.get("class_id", -1))
            vehicle_type = self._class_map.get(class_id)
            if vehicle_type is None:
                continue
            bbox = obj["bbox"]
            detections.append(
                Detection(
                    bbox=(int(bbox[0]), int(bbox[1]), int(bbox[2]), int(bbox[3])),
                    vehicle_type=vehicle_type,
                    confidence=float(obj.get("confidence", 0.0)),
                    class_id=class_id,
                    metadata={"source": "deepstream_nvinfer"},
                )
            )
        return DetectionResult(
            detections=detections,
            inference_ms=inference_ms,
            frame_width=frame_width,
            frame_height=frame_height,
        )

    def detect(self, frame: np.ndarray) -> DetectionResult:
        raise RuntimeError(
            "DeepStreamDetectorAdapter.detect() cannot execute locally without "
            "NVIDIA GPU + DeepStream SDK on Linux. Use CPU YOLO mode locally."
        )
