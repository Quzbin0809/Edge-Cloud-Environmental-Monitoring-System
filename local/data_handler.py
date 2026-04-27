#!/usr/bin/python3
# -*- coding: utf-8 -*-
"""
数据处理模块
负责从CSV文件读取数据、计算统计信息等
"""

import pandas as pd
import numpy as np
from typing import Tuple, Optional, Dict
import config


class DataHandler:
    """环境数据处理类"""

    def __init__(self, data_file: str = None):
        """
        初始化数据处理器

        Args:
            data_file: CSV数据文件路径，默认使用config中的配置
        """
        self.data_file = data_file or config.DATA_FILE

    def read_latest_data(self, sensor_type: str) -> Optional[float]:
        """
        读取指定传感器的最新数据

        Args:
            sensor_type: 传感器类型 (如 'temperature', 'humidity')

        Returns:
            最新的传感器值，失败返回None
        """
        try:
            data = pd.read_csv(self.data_file)
            if sensor_type in data.columns and len(data) > 0:
                return float(data[sensor_type].iloc[-1])
            return None
        except Exception as e:
            print(f"读取{sensor_type}数据时发生错误: {e}")
            return None

    def read_historical_data(self, sensor_type: str, num_points: int = None) -> Tuple[list, list]:
        """
        读取指定传感器的历史数据

        Args:
            sensor_type: 传感器类型
            num_points: 返回的数据点数，None表示返回所有数据

        Returns:
            (时间列表, 数值列表) 元组
        """
        try:
            data = pd.read_csv(self.data_file)

            if sensor_type not in data.columns:
                return [], []

            # 获取最后N个点
            if num_points:
                data = data.tail(num_points)

            times = data['time'].tolist() if 'time' in data.columns else list(range(len(data)))
            values = data[sensor_type].tolist()

            return times, values

        except Exception as e:
            print(f"读取{sensor_type}历史数据时发生错误: {e}")
            return [], []

    def get_statistics(self, sensor_type: str, num_points: int = None) -> Dict[str, float]:
        """
        计算指定传感器数据的统计信息

        Args:
            sensor_type: 传感器类型
            num_points: 计算统计的数据点数，None表示使用所有数据

        Returns:
            包含统计信息的字典 {'mean': 平均值, 'min': 最小值, 'max': 最大值, 'std': 标准差}
        """
        try:
            data = pd.read_csv(self.data_file)

            if sensor_type not in data.columns or len(data) == 0:
                return {'mean': 0, 'min': 0, 'max': 0, 'std': 0}

            # 获取最后N个点
            if num_points:
                data = data.tail(num_points)

            values = data[sensor_type].dropna()

            return {
                'mean': float(values.mean()) if len(values) > 0 else 0,
                'min': float(values.min()) if len(values) > 0 else 0,
                'max': float(values.max()) if len(values) > 0 else 0,
                'std': float(values.std()) if len(values) > 1 else 0
            }

        except Exception as e:
            print(f"计算{sensor_type}统计信息时发生错误: {e}")
            return {'mean': 0, 'min': 0, 'max': 0, 'std': 0}

    def get_all_sensor_data(self, num_points: int = None) -> Dict[str, dict]:
        """
        获取所有传感器的当前数据和统计信息

        Args:
            num_points: 用于统计的数据点数

        Returns:
            字典，键为传感器类型，值为包含current和stats的字典
        """
        result = {}

        for sensor_key in config.get_sensor_keys():
            current_value = self.read_latest_data(sensor_key)
            stats = self.get_statistics(sensor_key, num_points)

            result[sensor_key] = {
                'current': current_value,
                'stats': stats
            }

        return result

    def check_threshold(self, value: float, min_threshold: float, max_threshold: float) -> bool:
        """
        检查数值是否在阈值范围内

        Args:
            value: 要检查的值
            min_threshold: 最小阈值
            max_threshold: 最大阈值

        Returns:
            True表示正常（在范围内），False表示超出阈值
        """
        if value is None:
            return False
        return min_threshold <= value <= max_threshold

