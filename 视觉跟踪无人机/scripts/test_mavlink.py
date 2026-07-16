import asyncio
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from src.mavlink.connection import MavlinkConnection


async def main():
    print("MAVLink 通信测试")
    print("使用树莓派串口 /dev/ttyAMA0")
    
    mavlink = MavlinkConnection(connection_string="serial:///dev/ttyAMA0:1000000")
    
    connected = await mavlink.connect()
    if not connected:
        print("无法连接到飞控")
        return
    
    print("飞控连接成功")
    await asyncio.sleep(2)
    
    while True:
        position = mavlink.get_position()
        attitude = mavlink.get_attitude()
        battery = mavlink.get_battery()
        flight_mode = mavlink.get_flight_mode()
        
        print("\n=== 飞控状态 ===")
        if position:
            print(f"位置: lat={position.latitude_deg:.6f}, lon={position.longitude_deg:.6f}, alt={position.absolute_altitude_m:.2f}m")
        else:
            print("位置: 未知")
        
        if attitude:
            print(f"姿态: roll={attitude.roll_deg:.2f}, pitch={attitude.pitch_deg:.2f}, yaw={attitude.yaw_deg:.2f}")
        else:
            print("姿态: 未知")
        
        if battery:
            print(f"电池: {battery.remaining_percent:.0f}%")
        else:
            print("电池: 未知")
        
        if flight_mode:
            print(f"飞行模式: {flight_mode}")
        else:
            print("飞行模式: 未知")
        
        await asyncio.sleep(1)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n测试结束")