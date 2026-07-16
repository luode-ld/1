import time
import math
from mavsdk import System
from mavsdk.offboard import PositionNedYaw, VelocityNedYaw, OffboardError
from mavsdk.telemetry import Position, Attitude, Battery, FlightMode
from typing import Optional, Tuple
import asyncio


class MavlinkConnection:
    def __init__(self, connection_string: str = "udp://:14540", connect_timeout: float = 10.0):
        self.drone = System()
        self.connection_string = connection_string
        self.connect_timeout = connect_timeout
        self.is_connected = False
        self.is_offboard = False
        self._current_position: Optional[Position] = None
        self._current_attitude: Optional[Attitude] = None
        self._current_battery: Optional[Battery] = None
        self._current_flight_mode: Optional[FlightMode] = None

    async def connect(self) -> bool:
        try:
            await self.drone.connect(system_address=self.connection_string)
            print(f"正在连接到飞控: {self.connection_string}")
            
            async def wait_for_connection():
                async for state in self.drone.core.connection_state():
                    if state.is_connected:
                        return True
                return False
            
            connected = await asyncio.wait_for(wait_for_connection(), timeout=self.connect_timeout)
            
            if connected:
                self.is_connected = True
                print("飞控连接成功")
                await self._start_telemetry()
                return True
            else:
                print("连接超时")
                return False
                    
        except asyncio.TimeoutError:
            print(f"连接超时 (超过 {self.connect_timeout} 秒)")
            return False
        except Exception as e:
            print(f"连接失败: {e}")
            return False

    async def _start_telemetry(self) -> None:
        asyncio.create_task(self._subscribe_position())
        asyncio.create_task(self._subscribe_attitude())
        asyncio.create_task(self._subscribe_battery())
        asyncio.create_task(self._subscribe_flight_mode())

    async def _subscribe_position(self) -> None:
        async for position in self.drone.telemetry.position():
            self._current_position = position

    async def _subscribe_attitude(self) -> None:
        async for attitude in self.drone.telemetry.attitude_euler():
            self._current_attitude = attitude

    async def _subscribe_battery(self) -> None:
        async for battery in self.drone.telemetry.battery():
            self._current_battery = battery

    async def _subscribe_flight_mode(self) -> None:
        async for flight_mode in self.drone.telemetry.flight_mode():
            self._current_flight_mode = flight_mode

    def _body_to_ned(self, vx_body: float, vy_body: float) -> Tuple[float, float]:
        if self._current_attitude is None:
            return vx_body, vy_body
            
        yaw_rad = math.radians(self._current_attitude.yaw_deg)
        
        cos_yaw = math.cos(yaw_rad)
        sin_yaw = math.sin(yaw_rad)
        
        vx_ned = vx_body * cos_yaw - vy_body * sin_yaw
        vy_ned = vx_body * sin_yaw + vy_body * cos_yaw
        
        return vx_ned, vy_ned

    async def arm(self) -> bool:
        if not self.is_connected:
            print("飞控未连接")
            return False
            
        try:
            await self.drone.action.arm()
            print("无人机已解锁")
            return True
        except Exception as e:
            print(f"解锁失败: {e}")
            return False

    async def disarm(self) -> bool:
        if not self.is_connected:
            return False
            
        try:
            await self.drone.action.disarm()
            print("无人机已上锁")
            return True
        except Exception as e:
            print(f"上锁失败: {e}")
            return False

    async def takeoff(self) -> bool:
        if not self.is_connected:
            return False
            
        try:
            await self.drone.action.takeoff()
            print("起飞中...")
            return True
        except Exception as e:
            print(f"起飞失败: {e}")
            return False

    async def land(self) -> bool:
        if not self.is_connected:
            return False
            
        try:
            await self.drone.action.land()
            print("降落中...")
            return True
        except Exception as e:
            print(f"降落失败: {e}")
            return False

    async def return_to_launch(self) -> bool:
        if not self.is_connected:
            return False
            
        try:
            await self.drone.action.return_to_launch()
            print("正在返航...")
            return True
        except Exception as e:
            print(f"返航失败: {e}")
            return False

    async def start_offboard(self) -> bool:
        if not self.is_connected:
            return False
            
        try:
            await self.drone.offboard.set_position_ned(PositionNedYaw(0.0, 0.0, 0.0, 0.0))
            await self.drone.offboard.start()
            self.is_offboard = True
            print("已进入Offboard模式")
            return True
        except OffboardError as e:
            print(f"进入Offboard模式失败: {e}")
            return False

    async def stop_offboard(self) -> bool:
        if not self.is_offboard:
            return False
            
        try:
            await self.drone.offboard.stop()
            self.is_offboard = False
            print("已退出Offboard模式")
            return True
        except OffboardError as e:
            print(f"退出Offboard模式失败: {e}")
            return False

    async def set_velocity_ned(self, vx: float, vy: float, vz: float, yaw_rate: float = 0.0) -> bool:
        if not self.is_offboard:
            print("未进入Offboard模式")
            return False
            
        try:
            velocity = VelocityNedYaw(vx, vy, vz, yaw_rate)
            await self.drone.offboard.set_velocity_ned(velocity)
            return True
        except Exception as e:
            print(f"设置速度失败: {e}")
            return False

    async def set_velocity_body(self, vx_forward: float, vy_right: float, vz_up: float, yaw_rate: float = 0.0) -> bool:
        vx_ned, vy_ned = self._body_to_ned(vx_forward, vy_right)
        vz_ned = -vz_up
        
        return await self.set_velocity_ned(vx_ned, vy_ned, vz_ned, yaw_rate)

    async def set_position_ned(self, x: float, y: float, z: float, yaw: float = 0.0) -> bool:
        if not self.is_offboard:
            print("未进入Offboard模式")
            return False
            
        try:
            position = PositionNedYaw(x, y, z, yaw)
            await self.drone.offboard.set_position_ned(position)
            return True
        except Exception as e:
            print(f"设置位置失败: {e}")
            return False

    def get_position(self) -> Optional[Position]:
        return self._current_position

    def get_attitude(self) -> Optional[Attitude]:
        return self._current_attitude

    def get_battery(self) -> Optional[Battery]:
        return self._current_battery

    def get_flight_mode(self) -> Optional[FlightMode]:
        return self._current_flight_mode

    def check_battery_level(self, min_level: float = 30.0) -> bool:
        battery = self.get_battery()
        if battery is None:
            print("无法获取电池信息")
            return False
        if battery.remaining_percent < min_level:
            print(f"电池电量不足: {battery.remaining_percent:.0f}% (最低要求: {min_level}%)")
            return False
        return True

    async def get_distance_sensor_data(self) -> Optional[float]:
        try:
            async for distance in self.drone.telemetry.distance_sensor():
                return distance.current_distance_m
        except Exception as e:
            print(f"获取距离传感器数据失败: {e}")
            return None