#!/usr/bin/python3
# -*- coding: utf-8 -*-
import os
from dotenv import load_dotenv
load_dotenv()

"""
环境监控系统配置文件
定义传感器参数、阈值范围、显示设置等
"""

# ========== 传感器配置 ==========
# 每个传感器的配置包括：
# - name: 显示名称
# - unit: 单位
# - default_min: 默认最小阈值
# - default_max: 默认最大阈值
# - gauge_min: 仪表盘最小显示值
# - gauge_max: 仪表盘最大显示值

SENSORS = {
    'temperature': {
        'name': '温度',
        'unit': '℃',
        'default_min': 15.0,
        'default_max': 30.0,
        'gauge_min': 0,
        'gauge_max': 40,    
    },
    'humidity': {
        'name': '湿度',
        'unit': '%',
        'default_min': 30.0,
        'default_max': 70.0,
        'gauge_min': 0,
        'gauge_max': 100,
    }
}

# ========== 数据文件配置 ==========
# 数据文件放在项目根目录的 data/ 文件夹中（跨平台）
# Use the directory containing this file as the project base directory.
# The previous logic attempted to special-case a directory named '树莓派'
# and fall back to the parent directory, which caused DB_FILE to point
# outside the project when the repo directory name wasn't that exact
# string. That produced a new empty SQLite file and the "no such table"
# errors. Keep BASE_DIR stable and deterministic by using this file's
# directory directly.
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

DATA_DIR = os.path.join(BASE_DIR, 'data')
os.makedirs(DATA_DIR, exist_ok=True)

DATA_FILE = os.path.join(DATA_DIR, 'environment_data.csv')
DB_FILE = os.path.join(DATA_DIR, 'environment_data.db')

# ========== 刷新配置 ==========
REFRESH_INTERVAL = 5  # 自动刷新间隔（秒）

# ========== 数据历史配置 ==========
MAX_HISTORY_POINTS = 100  # 图表中显示的最大历史数据点数

# ========== 本地保存策略 ==========
# 当数据未发生变化时，允许最长间隔也要写一次到存储（秒），默认 10 分钟
SAVE_MAX_AGE_SECONDS = 600

# ========== UI配置 ==========
PAGE_TITLE = "环境监控系统"
PAGE_ICON = "🌡️"

# 状态指示器
STATUS_NORMAL = "✅ 正常"
STATUS_WARNING = "⚠️ 超出阈值"

# ========== 获取传感器列表 ==========
def get_sensor_keys():
    """返回所有配置的传感器键名列表"""
    return list(SENSORS.keys())

def get_sensor_config(sensor_key):
    """获取指定传感器的配置"""
    return SENSORS.get(sensor_key, None)


# ========== 云端上报配置（可选） ==========
# 若希望将采集到的数据同时上报到云端，请修改下面配置并将 CLOUD_ENABLED 设为 True
CLOUD_ENABLED = True
# 云端接收数据的完整 URL，例如 https://api.example.com/ingest
CLOUD_URL = os.getenv("CLOUD_URL")
# 可选的 API Key（如果云端需要认证）
CLOUD_API_KEY = ""
# 请求超时时间（秒）
CLOUD_TIMEOUT = 5
# 本地未发送队列文件（newline-delimited JSON）
CLOUD_QUEUE_FILE = 'unsent_queue.jsonl'



