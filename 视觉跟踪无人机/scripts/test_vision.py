import cv2
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from src.vision.detector import YOLODetector, VideoStream


def main():
    print("YOLO11n 视觉检测测试")
    print("使用CSI摄像头 (OV5647)")
    
    detector = YOLODetector(model_path="yolo11n.pt", conf_threshold=0.5)
    video_stream = VideoStream(source=0, width=640, height=480, use_csi=True)
    
    print(f"摄像头分辨率: {video_stream.width}x{video_stream.height}")
    print("按 'q' 退出测试")
    
    while True:
        ret, frame = video_stream.read()
        if not ret:
            print("无法读取视频帧")
            break
        
        detections = detector.detect(frame)
        frame = detector.draw_detections(frame, detections)
        
        cv2.imshow("YOLO11n Test", frame)
        
        if cv2.waitKey(1) & 0xFF == ord('q'):
            break
    
    video_stream.release()
    cv2.destroyAllWindows()
    print("测试结束")


if __name__ == "__main__":
    main()