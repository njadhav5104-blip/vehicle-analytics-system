"""CPU-compatible YOLO vehicle detector using Ultralytics and OpenCV."""

import logging
import time
from pathlib import Path

import numpy as np

from detection.base import (
    COCO_VEHICLE_CLASS_MAP,
    BaseDetector,
    Detection,
    DetectionResult,
)

logger = logging.getLogger(__name__)


class YoloCpuDetector(BaseDetector):
    """Runs YOLO vehicle detection strictly on CPU (`device='cpu'`)."""

    def __init__(
        self,
        model_path: str | Path = "models/yolov8n.pt",
        *,
        confidence_threshold: float = 0.35,
        iou_threshold: float = 0.45,
        imgsz: int = 640,
        class_map: dict[int, str] | None = None,
    ) -> None:
        self._model_path = Path(model_path)
        self._model_path.parent.mkdir(parents=True, exist_ok=True)
        self._confidence_threshold = confidence_threshold
        self._iou_threshold = iou_threshold
        self._imgsz = imgsz
        self._class_map = class_map or dict(COCO_VEHICLE_CLASS_MAP)
        self._target_class_ids = sorted(self._class_map.keys())
        self._model = self._load_model()

    def _load_model(self):
        from ultralytics import YOLO

        logger.info("Loading YOLO CPU model from '%s'", self._model_path)
        model = YOLO(str(self._model_path))
        return model

    @property
    def backend_name(self) -> str:
        return f"yolo-cpu ({self._model_path.name})"

    def detect(self, frame: np.ndarray) -> DetectionResult:
        """Detect cars, buses, trucks, and motorcycles on a BGR frame using CPU."""
        if frame is None or frame.size == 0:
            raise ValueError("Input frame is empty.")

        height, width = frame.shape[:2]
        start = time.perf_counter()
        results = self._model.predict(
            source=frame,
            device="cpu",
            conf=self._confidence_threshold,
            iou=self._iou_threshold,
            imgsz=self._imgsz,
            classes=self._target_class_ids,
            verbose=False,
        )
        inference_ms = (time.perf_counter() - start) * 1000.0

        detections: list[Detection] = []
        if results:
            boxes = results[0].boxes
            if boxes is not None and len(boxes) > 0:
                xyxy_list = boxes.xyxy.cpu().tolist()
                conf_list = boxes.conf.cpu().tolist()
                cls_list = boxes.cls.cpu().tolist()

                for coords, conf, cls_val in zip(xyxy_list, conf_list, cls_list):
                    class_id = int(cls_val)
                    vehicle_type = self._class_map.get(class_id)
                    if vehicle_type is None:
                        continue
                    x1 = max(0, min(width - 1, int(round(coords[0]))))
                    y1 = max(0, min(height - 1, int(round(coords[1]))))
                    x2 = max(0, min(width, int(round(coords[2]))))
                    y2 = max(0, min(height, int(round(coords[3]))))
                    if x2 <= x1 or y2 <= y1:
                        continue

                    detections.append(
                        Detection(
                            bbox=(x1, y1, x2, y2),
                            vehicle_type=vehicle_type,
                            confidence=float(conf),
                            class_id=class_id,
                        )
                    )

        return DetectionResult(
            detections=detections,
            inference_ms=inference_ms,
            frame_width=width,
            frame_height=height,
        )
