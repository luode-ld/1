import cv2
import time
import subprocess
import os
from ultralytics import YOLO
from typing import List, Tuple, Optional


class TargetDetectionResult:
    def __init__(self, x1: float, y1: float, x2: float, y2: float, confidence: float, class_id: int, class_name: str):
        self.x1 = x1
        self.y1 = y1
        self.x2 = x2
        self.y2 = y2
        self.confidence = confidence
        self.class_id = class_id
        self.class_name = class_name

    @property
    def center_x(self) -> float:
        return (self.x1 + self.x2) / 2

    @property
    def center_y(self) -> float:
        return (self.y1 + self.y2) / 2

    @property
    def width(self) -> float:
        return self.x2 - self.x1

    @property
    def height(self) -> float:
        return self.y2 - self.y1


class YOLODetector:
    def __init__(self, model_path: str = "yolo11n.pt", conf_threshold: float = 0.5, iou_threshold: float = 0.45, target_class: Optional[int] = None):
        self.model = YOLO(model_path)
        self.conf_threshold = conf_threshold
        self.iou_threshold = iou_threshold
        self.target_class = target_class
        self.fps = 0.0
        self._last_frame_time = time.time()

    def detect(self, frame: cv2.Mat) -> List[TargetDetectionResult]:
        results = self.model(frame, conf=self.conf_threshold, iou=self.iou_threshold, verbose=False)
        
        detections = []
        for result in results:
            for box in result.boxes:
                class_id = int(box.cls[0])
                if self.target_class is not None and class_id != self.target_class:
                    continue
                
                class_name = result.names[class_id]
                x1, y1, x2, y2 = box.xyxy[0].tolist()
                confidence = float(box.conf[0])
                
                detections.append(TargetDetectionResult(x1, y1, x2, y2, confidence, class_id, class_name))
        
        self._update_fps()
        return detections

    def _update_fps(self) -> None:
        current_time = time.time()
        elapsed = current_time - self._last_frame_time
        if elapsed > 0:
            self.fps = 1.0 / elapsed
        self._last_frame_time = current_time

    def draw_detections(self, frame: cv2.Mat, detections: List[TargetDetectionResult]) -> cv2.Mat:
        output_frame = frame.copy()
        
        for det in detections:
            color = (0, 255, 0) if det.confidence > 0.7 else (0, 165, 255)
            
            cv2.rectangle(output_frame, (int(det.x1), int(det.y1)), (int(det.x2), int(det.y2)), color, 2)
            
            label = f"{det.class_name}: {det.confidence:.2f}"
            label_size, _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 1)
            label_y = max(int(det.y1), label_size[1] + 10)
            
            cv2.rectangle(output_frame, (int(det.x1), label_y - label_size[1] - 10),
                          (int(det.x1) + label_size[0], label_y), color, -1)
            cv2.putText(output_frame, label, (int(det.x1), label_y - 5),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 0), 1)
        
        cv2.putText(output_frame, f"FPS: {self.fps:.1f}", (10, 30),
                    cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 2)
        
        return output_frame

    def get_largest_target(self, detections: List[TargetDetectionResult]) -> Optional[TargetDetectionResult]:
        if not detections:
            return None
        
        largest = detections[0]
        max_area = largest.width * largest.height
        
        for det in detections[1:]:
            area = det.width * det.height
            if area > max_area:
                max_area = area
                largest = det
        
        return largest


class VideoStream:
    def __init__(self, source: int = 0, width: int = 640, height: int = 480, use_csi: bool = False):
        self.use_csi = use_csi
        self.width = width
        self.height = height
        
        if use_csi:
            self._init_csi_camera()
        else:
            self._init_usb_camera(source)

    def _init_usb_camera(self, source: int):
        self.cap = cv2.VideoCapture(source)
        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.width)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.height)
        
        if not self.cap.isOpened():
            raise ValueError(f"无法打开USB摄像头: {source}")

    def _init_csi_camera(self):
        gstreamer_pipeline = (
            "libcamerasrc ! "
            f"video/x-raw, width={self.width}, height={self.height}, framerate=30/1 ! "
            "videoconvert ! "
            "appsink"
        )
        self.cap = cv2.VideoCapture(gstreamer_pipeline, cv2.CAP_GSTREAMER)
        
        if not self.cap.isOpened():
            raise ValueError("无法打开CSI摄像头，请确保已启用CSI摄像头")

    def read(self) -> Tuple[bool, cv2.Mat]:
        return self.cap.read()

    def release(self) -> None:
        self.cap.release()

    @property
    def width(self) -> int:
        return int(self._width)

    @width.setter
    def width(self, value: int):
        self._width = value

    @property
    def height(self) -> int:
        return int(self._height)

    @height.setter
    def height(self, value: int):
        self._height = value