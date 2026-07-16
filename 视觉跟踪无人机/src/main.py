import asyncio
import cv2
import signal
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from src.vision.detector import YOLODetector, VideoStream, TargetDetectionResult
from src.mavlink.connection import MavlinkConnection
from src.controller.tracker import TrackingController
from src.utils.logger import setup_logger
from src.utils.config import AppConfig


class DroneTracker:
    def __init__(self, config: AppConfig = AppConfig()):
        self.config = config
        self.logger = setup_logger("drone_tracker")
        self.running = False
        
        self.detector = YOLODetector(
            model_path=config.vision.model_path,
            conf_threshold=config.vision.conf_threshold,
            iou_threshold=config.vision.iou_threshold,
            target_class=config.vision.target_class
        )
        
        self.video_stream = VideoStream(
            source=0,
            width=config.vision.image_width,
            height=config.vision.image_height,
            use_csi=config.vision.use_csi
        )
        
        self.mavlink = MavlinkConnection(config.mavlink.connection_string)
        
        self.tracker = TrackingController(
            image_width=config.vision.image_width,
            image_height=config.vision.image_height,
            kp_x=config.tracker.kp_x,
            kp_y=config.tracker.kp_y,
            kp_z=config.tracker.kp_z,
            max_velocity_x=config.tracker.max_velocity_x,
            max_velocity_y=config.tracker.max_velocity_y,
            max_velocity_z=config.tracker.max_velocity_z,
            target_size_ratio=config.tracker.target_size_ratio
        )
        
        self.video_writer = None
        if config.save_video:
            fourcc = cv2.VideoWriter_fourcc(*"mp4v")
            self.video_writer = cv2.VideoWriter(
                config.video_save_path,
                fourcc,
                30.0,
                (config.vision.image_width, config.vision.image_height)
            )

    async def run(self):
        self.running = True
        self.logger.info("视觉跟踪无人机系统启动")

        await self.mavlink.connect()
        
        if not self.mavlink.is_connected:
            self.logger.error("无法连接到飞控，程序退出")
            return

        await asyncio.sleep(2)
        
        if not await self._safety_check():
            self.logger.error("安全检查未通过，程序退出")
            return

        if not await self._confirm_launch():
            self.logger.info("用户取消起飞")
            return

        await self.mavlink.arm()
        await asyncio.sleep(1)
        
        await self.mavlink.takeoff()
        self.logger.info("无人机起飞中...")
        await asyncio.sleep(5)
        
        await self.mavlink.start_offboard()
        self.logger.info("进入Offboard模式，开始视觉跟踪")

        tracking_task = asyncio.create_task(self._tracking_loop())
        keyboard_task = asyncio.create_task(self._keyboard_input())

        try:
            await asyncio.gather(tracking_task, keyboard_task)
        except asyncio.CancelledError:
            self.logger.info("任务被取消")
        finally:
            await self._cleanup()

    async def _safety_check(self) -> bool:
        self.logger.info("=== 安全检查 ===")
        
        checks = [
            ("飞控连接", self.mavlink.is_connected),
            ("电池电量", self.mavlink.check_battery_level(30.0)),
        ]
        
        all_passed = True
        for check_name, passed in checks:
            status = "✓ 通过" if passed else "✗ 失败"
            self.logger.info(f"  {check_name}: {status}")
            if not passed:
                all_passed = False
        
        if all_passed:
            self.logger.info("安全检查全部通过")
        else:
            self.logger.warning("安全检查未通过")
        
        return all_passed

    async def _confirm_launch(self) -> bool:
        print("\n=== 起飞确认 ===")
        print("请确认以下事项:")
        print("  1. 无人机已放置在安全区域")
        print("  2. 遥控器已准备好紧急接管")
        print("  3. GPS信号良好")
        print("  4. 周围没有障碍物")
        
        while True:
            try:
                loop = asyncio.get_event_loop()
                response = await loop.run_in_executor(None, input, "确认起飞? (y/n): ")
                
                if response.lower() == 'y':
                    return True
                elif response.lower() == 'n':
                    return False
                else:
                    print("请输入 'y' 或 'n'")
            except Exception:
                return False

    async def _tracking_loop(self):
        while self.running:
            ret, frame = self.video_stream.read()
            if not ret:
                self.logger.warning("无法读取视频帧")
                await asyncio.sleep(0.1)
                continue

            detections = self.detector.detect(frame)
            target = self.detector.get_largest_target(detections)

            if target:
                self.logger.debug(f"检测到目标: {target.class_name} (置信度: {target.confidence:.2f})")
                
            vel_x, vel_y, vel_z = self.tracker.calculate_velocity(target)
            
            await self.mavlink.set_velocity_body(vel_x, vel_y, vel_z)

            status = self.tracker.get_tracking_status()
            if status["target_lost"]:
                self.logger.warning("目标丢失")

            if self.config.show_video:
                frame = self.detector.draw_detections(frame, detections)
                if target:
                    cv2.circle(frame, (int(target.center_x), int(target.center_y)), 5, (0, 0, 255), -1)
                    cv2.line(frame, 
                             (int(self.tracker.image_center_x), int(self.tracker.image_center_y)),
                             (int(target.center_x), int(target.center_y)),
                             (0, 0, 255), 2)
                cv2.imshow("Vision Tracking", frame)

                if cv2.waitKey(1) & 0xFF == ord('q'):
                    self.running = False
                    break

            if self.video_writer and self.config.save_video:
                self.video_writer.write(frame)

            await asyncio.sleep(0.033)

    async def _keyboard_input(self):
        while self.running:
            try:
                loop = asyncio.get_event_loop()
                key = await loop.run_in_executor(None, input, "输入命令 (q:退出, l:降落, r:返航): ")
                
                if key.lower() == 'q':
                    self.running = False
                    self.logger.info("收到退出命令")
                elif key.lower() == 'l':
                    await self.mavlink.land()
                    self.logger.info("收到降落命令")
                elif key.lower() == 'r':
                    await self.mavlink.return_to_launch()
                    self.logger.info("收到返航命令")
            except Exception:
                pass

    async def _cleanup(self):
        self.logger.info("清理资源...")
        
        if self.mavlink.is_offboard:
            await self.mavlink.stop_offboard()
        
        await self.mavlink.land()
        await asyncio.sleep(5)
        
        await self.mavlink.disarm()
        
        self.video_stream.release()
        
        if self.video_writer:
            self.video_writer.release()
        
        cv2.destroyAllWindows()
        
        self.logger.info("系统已关闭")


def signal_handler(signal_num, frame):
    print("\n收到终止信号，正在退出...")
    os._exit(0)


if __name__ == "__main__":
    signal.signal(signal.SIGINT, signal_handler)
    
    config = AppConfig()
    config.vision.target_class = 0
    
    tracker = DroneTracker(config)
    
    try:
        asyncio.run(tracker.run())
    except KeyboardInterrupt:
        print("程序被用户中断")