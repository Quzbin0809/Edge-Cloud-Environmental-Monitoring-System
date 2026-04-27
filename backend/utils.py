#!/usr/bin/python3
# -*- coding: utf-8 -*-
import os
import csv


def append_csv(csv_file, timestamp, temperature, humidity):
    """以项目中相同的 CSV 格式追加一行数据（如果不存在则创建表头）"""
    need_header = not os.path.exists(csv_file)
    # 如果目录不存在，创建目录
    dirpath = os.path.dirname(csv_file)
    if dirpath and not os.path.exists(dirpath):
        os.makedirs(dirpath, exist_ok=True)

    with open(csv_file, mode='a', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        if need_header:
            writer.writerow(['time', 'temperature', 'humidity'])
        writer.writerow([timestamp, f"{float(temperature):.1f}", f"{float(humidity):.1f}"])
