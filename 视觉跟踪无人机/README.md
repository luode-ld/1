# 视觉跟踪无人机系统

基于PIX飞控和树莓派的视觉跟踪无人机项目，使用YOLO11n进行目标检测和跟踪。

## 硬件清单

| 组件 | 型号 | 说明 |
|------|------|------|
| 飞控 | PIXHAWK (PX4固件) | 飞行控制器 |
| 计算机 | 树莓派5 | 视觉处理和决策 |
| 摄像头 | CSI摄像头 OV5647 | 实时视频采集 |
| 通信 | 树莓派UART串口 | 树莓派与飞控通信 |
| 遥控器 | 支持S.BUS的RC遥控器 | 紧急接管 |
| 电池 | 3S LiPo电池 4200mAh | 动力电源 |

## 硬件接线

### 树莓派串口连接 (UART)

```
树莓派 GPIO14 (TXD) → PIXHAWK TELEM2 RX (引脚2)
树莓派 GPIO15 (RXD) → PIXHAWK TELEM2 TX (引脚3)  
树莓派 GND (引脚6) → PIXHAWK TELEM2 GND (引脚1)
```

**树莓派5引脚图**:
```
GPIO编号:
- Pin 6: GND
- Pin 8: GPIO14 (TXD) - 发送数据到飞控
- Pin 10: GPIO15 (RXD) - 接收飞控数据
```

**PIXHAWK TELEM2引脚定义**:
```
引脚1: GND
引脚2: TX (输出) - 飞控发送数据
引脚3: RX (输入) - 飞控接收数据
引脚4: VCC (5V) - 可选供电
```

### CSI摄像头连接

OV5647摄像头通过CSI接口直接连接到树莓派5的摄像头端口。

## 树莓派串口配置

### 禁用串口控制台

编辑 `/boot/firmware/config.txt`，添加或修改：

```bash
sudo nano /boot/firmware/config.txt
```

确保以下设置：
```
enable_uart=1
dtoverlay=uart0  # 启用UART0 (GPIO14/GPIO15)
```

编辑 `/boot/firmware/cmdline.txt`，移除 `console=serial0,115200` 参数：

```bash
sudo nano /boot/firmware/cmdline.txt
```

### 配置串口权限

```bash
sudo usermod -aG dialout pi
sudo chmod 666 /dev/ttyAMA0
```

### 验证串口

```bash
ls -la /dev/ttyAMA0
```

应该看到类似输出：
```
crw-rw-rw- 1 root dialout 204, 64 Jul 16 10:00 /dev/ttyAMA0
```

## CSI摄像头配置

### 启用摄像头

```bash
sudo raspi-config
```

选择 `Interface Options` → `Camera` → 选择 `Yes`

### 验证摄像头

```bash
libcamera-hello
```

如果看到预览画面，说明摄像头配置成功。

## PX4参数配置

使用QGroundControl连接飞控后，配置以下关键参数：

### MAVLink配置

| 参数 | 值 | 说明 |
|------|-----|------|
| MAV_1_CONFIG | TELEM2 | 使用TELEM2端口 |
| MAV_1_MODE | Normal | 正常模式 |
| MAV_1_RATE | 1000000 | 波特率1Mbps |
| MAV_1_FORWARD | 0 | 不转发 |

### Offboard模式配置

| 参数 | 值 | 说明 |
|------|-----|------|
| COM_RC_IN_MODE | 0 | 遥控器输入正常 |
| NAV_RCL_ACT | 1 | RC丢失时执行返航 |
| OF_LOITER | 1 | Offboard模式下允许悬停 |
| OF_RCL_ACT | 1 | RC丢失时退出Offboard |

### 安全配置

| 参数 | 值 | 说明 |
|------|-----|------|
| RTL_DESCEND_ALT | 10 | 返航下降高度(m) |
| RTL_LAND_DELAY | 0 | 返航悬停延迟(秒) |
| BAT_LOW_VOLT | 10.5 | 低电压报警(3S) |
| BAT_CRIT_VOLT | 10.0 | 临界电压(3S) |

## 软件安装

### 树莓派系统准备

1. 安装Raspberry Pi OS Bookworm (推荐Lite版本)
2. 更新系统:
   ```bash
   sudo apt update && sudo apt upgrade -y
   ```

### 安装必要依赖

```bash
sudo apt install -y python3-venv python3-dev libgstreamer1.0-dev \
    libgstreamer-plugins-base1.0-dev gstreamer1.0-plugins-good \
    gstreamer1.0-plugins-bad gstreamer1.0-plugins-ugly \
    gstreamer1.0-libav libcamera-dev
```

### Python环境配置

```bash
python3 -m venv drone_env
source drone_env/bin/activate
pip install -r requirements.txt
```

### 安装YOLO11n模型

模型会在首次运行时自动下载，也可以手动下载：

```bash
wget https://github.com/ultralytics/assets/releases/download/v8.3.0/yolo11n.pt
```

## 运行说明

### 1. 测试视觉检测

```bash
python scripts/test_vision.py
```

### 2. 测试MAVLink通信

```bash
python scripts/test_mavlink.py
```

### 3. 运行主程序

```bash
python src/main.py
```

## 系统架构

```
┌─────────────────────────────────────────────────────────────┐
│                      树莓派5 (视觉处理)                        │
│  ┌─────────────┐    ┌──────────────┐    ┌──────────────┐    │
│  │  CSI摄像头  │───▶│  YOLO11n检测  │───▶│  跟踪控制器  │    │
│  │   OV5647   │    │  YOLODetector │    │TrackingCtrl │    │
│  └─────────────┘    └──────────────┘    └──────┬───────┘    │
│                                                 │           │
│                                                 ▼           │
│  ┌─────────────────────────────────────────────────────┐    │
│  │              MAVLink通信模块 (MavlinkConnection)       │    │
│  │  - UART串口通信 (/dev/ttyAMA0)                        │    │
│  │  - 机体坐标系 → NED坐标系转换                          │    │
│  │  - Offboard模式控制                                   │    │
│  └─────────────────────────────────────────────────────┘    │
│                          │                                  │
│                          ▼                                  │
└─────────────────────────┼───────────────────────────────────┘
                          │ MAVLink (UART串口 1Mbps)
                          ▼
┌─────────────────────────────────────────────────────────────┐
│                      PIXHAWK飞控                            │
│  ┌─────────────┐    ┌──────────────┐    ┌──────────────┐    │
│  │   传感器    │───▶│  姿态解算    │───▶│  飞行控制    │    │
│  │  GPS/IMU   │    │   EKF融合    │    │   PID控制    │    │
│  └─────────────┘    └──────────────┘    └──────────────┘    │
└─────────────────────────────────────────────────────────────┘
```

## 控制流程

1. **目标检测**: YOLO11n检测图像中的目标，输出bounding box
2. **目标选择**: 选择最大的目标作为跟踪对象
3. **偏移计算**: 计算目标中心与图像中心的偏移量
4. **速度指令**: 根据偏移量计算机体坐标系下的速度指令
5. **坐标系转换**: 将机体坐标系速度转换为NED坐标系
6. **发送指令**: 通过MAVLink发送Offboard速度指令

## 安全机制

- **RC紧急接管**: 遥控器信号丢失时自动退出Offboard模式
- **电池保护**: 电量低于30%时拒绝起飞
- **目标丢失处理**: 连续30帧未检测到目标时停止移动
- **用户确认**: 起飞前需要用户手动确认

## 键盘命令

| 命令 | 功能 |
|------|------|
| `q` | 退出程序并降落 |
| `l` | 立即降落 |
| `r` | 返航 |

## 配置说明

编辑 `src/utils/config.py` 修改参数：

```python
# 视觉配置
vision.model_path = "yolo11n.pt"      # 模型路径
vision.conf_threshold = 0.5           # 置信度阈值
vision.target_class = 0               # 目标类别 (0=person)
vision.use_csi = True                 # 使用CSI摄像头

# 跟踪配置
tracker.kp_x = 0.005                  # X轴比例系数
tracker.kp_y = 0.005                  # Y轴比例系数
tracker.kp_z = 0.002                  # Z轴比例系数
tracker.max_velocity_x = 1.5          # 最大X速度 (m/s)
tracker.max_velocity_y = 1.5          # 最大Y速度 (m/s)
tracker.max_velocity_z = 1.0          # 最大Z速度 (m/s)

# MAVLink配置
mavlink.connection_string = "serial:///dev/ttyAMA0:1000000"
```

## 常见问题

### Q: 树莓派无法连接飞控？
- 检查串口权限: `sudo usermod -aG dialout pi`
- 确认 `/boot/firmware/config.txt` 中 `enable_uart=1`
- 确认PX4的TELEM2参数配置正确

### Q: CSI摄像头无法工作？
- 运行 `libcamera-hello` 验证摄像头是否正常
- 确认已在 `raspi-config` 中启用摄像头
- 检查摄像头排线是否插紧

### Q: YOLO推理速度慢？
- 使用更小的模型 (yolo11n)
- 降低图像分辨率
- 树莓派5性能较好，可尝试更高分辨率

### Q: 无人机跟踪不稳定？
- 调整PID参数
- 降低最大速度
- 确保摄像头帧率稳定

## 许可证

MIT License