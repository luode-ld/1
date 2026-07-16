import time
from typing import Optional, Tuple
from src.vision.detector import TargetDetectionResult


class TrackingController:
    def __init__(self, 
                 image_width: int = 640, 
                 image_height: int = 480,
                 kp_x: float = 0.005,
                 kp_y: float = 0.005,
                 kp_z: float = 0.002,
                 max_velocity_x: float = 1.5,
                 max_velocity_y: float = 1.5,
                 max_velocity_z: float = 1.0,
                 target_size_ratio: float = 0.3):
        self.image_width = image_width
        self.image_height = image_height
        self.kp_x = kp_x
        self.kp_y = kp_y
        self.kp_z = kp_z
        self.max_vel_x = max_velocity_x
        self.max_vel_y = max_velocity_y
        self.max_vel_z = max_velocity_z
        self.target_size_ratio = target_size_ratio
        
        self.image_center_x = image_width / 2
        self.image_center_y = image_height / 2
        
        self.last_update_time = time.time()
        self.target_lost_count = 0
        self.max_lost_frames = 30

    def calculate_velocity(self, target: Optional[TargetDetectionResult]) -> Tuple[float, float, float]:
        current_time = time.time()
        dt = current_time - self.last_update_time
        self.last_update_time = current_time

        if target is None:
            self.target_lost_count += 1
            if self.target_lost_count >= self.max_lost_frames:
                return 0.0, 0.0, 0.0
            return 0.0, 0.0, 0.0

        self.target_lost_count = 0

        offset_x = target.center_x - self.image_center_x
        offset_y = target.center_y - self.image_center_y

        target_area_ratio = (target.width * target.height) / (self.image_width * self.image_height)
        size_error = self.target_size_ratio - target_area_ratio

        vel_x = offset_x * self.kp_x
        vel_y = offset_y * self.kp_y
        vel_z = size_error * self.kp_z

        vel_x = max(-self.max_vel_x, min(self.max_vel_x, vel_x))
        vel_y = max(-self.max_vel_y, min(self.max_vel_y, vel_y))
        vel_z = max(-self.max_vel_z, min(self.max_vel_z, vel_z))

        return vel_x, vel_y, vel_z

    def get_tracking_status(self) -> dict:
        return {
            "target_lost": self.target_lost_count >= self.max_lost_frames,
            "lost_frames": self.target_lost_count,
            "max_lost_frames": self.max_lost_frames
        }


class PositionController:
    def __init__(self, kp: float = 1.0, ki: float = 0.1, kd: float = 0.05):
        self.kp = kp
        self.ki = ki
        self.kd = kd
        self.integral_x = 0.0
        self.integral_y = 0.0
        self.integral_z = 0.0
        self.last_error_x = 0.0
        self.last_error_y = 0.0
        self.last_error_z = 0.0
        self.last_time = time.time()

    def reset(self) -> None:
        self.integral_x = 0.0
        self.integral_y = 0.0
        self.integral_z = 0.0
        self.last_error_x = 0.0
        self.last_error_y = 0.0
        self.last_error_z = 0.0
        self.last_time = time.time()

    def compute(self, error_x: float, error_y: float, error_z: float) -> Tuple[float, float, float]:
        current_time = time.time()
        dt = current_time - self.last_time
        if dt <= 0:
            dt = 0.001

        self.integral_x += error_x * dt
        self.integral_y += error_y * dt
        self.integral_z += error_z * dt

        derivative_x = (error_x - self.last_error_x) / dt
        derivative_y = (error_y - self.last_error_y) / dt
        derivative_z = (error_z - self.last_error_z) / dt

        self.last_error_x = error_x
        self.last_error_y = error_y
        self.last_error_z = error_z
        self.last_time = current_time

        output_x = self.kp * error_x + self.ki * self.integral_x + self.kd * derivative_x
        output_y = self.kp * error_y + self.ki * self.integral_y + self.kd * derivative_y
        output_z = self.kp * error_z + self.ki * self.integral_z + self.kd * derivative_z

        return output_x, output_y, output_z