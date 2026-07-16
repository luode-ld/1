#!/bin/bash

set -e

echo "============================================="
echo "  视觉跟踪无人机 - 树莓派5配置脚本"
echo "============================================="
echo ""

echo "[1/6] 更新系统..."
sudo apt update && sudo apt upgrade -y

echo ""
echo "[2/6] 配置串口..."
echo "启用UART..."
echo "enable_uart=1" | sudo tee -a /boot/firmware/config.txt
echo "dtoverlay=uart0" | sudo tee -a /boot/firmware/config.txt

echo "禁用串口控制台..."
sudo sed -i '/console=serial0,115200/d' /boot/firmware/cmdline.txt

echo "设置串口权限..."
sudo usermod -aG dialout pi
sudo chmod 666 /dev/ttyAMA0

echo ""
echo "[3/6] 启用CSI摄像头..."
sudo raspi-config nonint do_camera 0

echo ""
echo "[4/6] 安装系统依赖..."
sudo apt install -y python3-venv python3-dev libgstreamer1.0-dev \
    libgstreamer-plugins-base1.0-dev gstreamer1.0-plugins-good \
    gstreamer1.0-plugins-bad gstreamer1.0-plugins-ugly \
    gstreamer1.0-libav libcamera-dev

echo ""
echo "[5/6] 创建Python虚拟环境..."
if [ ! -d "drone_env" ]; then
    python3 -m venv drone_env
fi

echo "安装Python依赖..."
source drone_env/bin/activate
pip install ultralytics==8.3.22 mavsdk==1.6.0 opencv-python==4.10.0.84 numpy==1.26.4

echo ""
echo "[6/6] 验证配置..."
echo "检查串口设备..."
if [ -e /dev/ttyAMA0 ]; then
    echo "✓ 串口设备存在: /dev/ttyAMA0"
else
    echo "✗ 串口设备不存在"
fi

echo "检查摄像头..."
libcamera-hello --list-cameras 2>/dev/null || echo "注意: 摄像头检查需要重启后生效"

echo ""
echo "============================================="
echo "  配置完成!"
echo "============================================="
echo ""
echo "请重启树莓派以应用所有更改:"
echo "  sudo reboot"
echo ""
echo "重启后运行以下命令测试:"
echo "  source drone_env/bin/activate"
echo "  python scripts/test_vision.py"
echo "  python scripts/test_mavlink.py"