from dataclasses import dataclass


@dataclass
class VisionConfig:
    model_path: str = "yolo11n.pt"
    conf_threshold: float = 0.5
    iou_threshold: float = 0.45
    target_class: int = None
    image_width: int = 640
    image_height: int = 480
    use_csi: bool = True


@dataclass
class MavlinkConfig:
    connection_string: str = "serial:///dev/ttyAMA0:1000000"
    offboard_update_rate: float = 10.0


@dataclass
class TrackerConfig:
    kp_x: float = 0.005
    kp_y: float = 0.005
    kp_z: float = 0.002
    max_velocity_x: float = 1.5
    max_velocity_y: float = 1.5
    max_velocity_z: float = 1.0
    target_size_ratio: float = 0.3


@dataclass
class AppConfig:
    vision: VisionConfig = VisionConfig()
    mavlink: MavlinkConfig = MavlinkConfig()
    tracker: TrackerConfig = TrackerConfig()
    show_video: bool = True
    save_video: bool = False
    video_save_path: str = "output.mp4"