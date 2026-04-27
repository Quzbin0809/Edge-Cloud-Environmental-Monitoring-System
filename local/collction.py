#!/usr/bin/python3
# -*- coding: utf-8 -*-
# 环境数据采集程序：连续采集温湿度并存储到 CSV 文件
# 使用 adafruit-circuitpython-dht 库驱动 DHT11 传感器

import time
import datetime
import csv
import os
import sys
import json
import board
import adafruit_dht
import requests

# 确保能导入到项目根目录的模块（如 config）
ROOT = os.path.dirname(os.path.dirname(__file__))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

# 导入配置文件
try:
    import config
    CSV_FILE = config.DATA_FILE
    INTERVAL = config.REFRESH_INTERVAL
except ImportError:
    # 如果无法导入config，使用默认值
    CSV_FILE = "environment_data.csv"
    INTERVAL = 5

# ========== 配置参数 ==========
SENSOR_PIN = board.D17      # 传感器连接的 GPIO 引脚（BCM 编号 17），可根据实际修改
# ===============================

def initialize_csv():
    """如果 CSV 文件不存在，则创建并写入表头"""
    if not os.path.exists(CSV_FILE):
        with open(CSV_FILE, mode='w', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            writer.writerow(['time', 'temperature', 'humidity'])
        print(f"已创建数据文件：{CSV_FILE}")

def read_sensor(dht):
    """读取一次温湿度，返回 (温度, 湿度) 元组，失败时返回 (None, None)"""
    try:
        # 短暂延时使传感器稳定（可根据需要调整）
        time.sleep(1)
        temperature = dht.temperature
        humidity = dht.humidity
        if temperature is not None and humidity is not None:
            return temperature, humidity
        else:
            return None, None
    except RuntimeError as error:
        # 传感器读取时的常见错误（如信号不稳定）
        print(f"读取错误: {error.args[0]}")
        return None, None

def append_data(timestamp, temperature, humidity):
    """将一条数据追加到 CSV 文件"""
    with open(CSV_FILE, mode='a', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow([timestamp, f"{temperature:.1f}", f"{humidity:.1f}"])


def send_to_cloud(timestamp, temperature, humidity):
    """将一条数据 POST 到云端，成功返回 True，失败返回 False"""
    try:
        if not getattr(config, 'CLOUD_ENABLED', False):
            return True
        url = getattr(config, 'CLOUD_URL', '')
        if not url:
            print("CLOUD_URL 未配置，跳过上报")
            return False

        payload = {
            'time': timestamp,
            'temperature': round(float(temperature), 1),
            'humidity': round(float(humidity), 1)
        }

        headers = {'Content-Type': 'application/json'}
        api_key = getattr(config, 'CLOUD_API_KEY', '')
        if api_key:
            headers['Authorization'] = f"Bearer {api_key}"

        timeout = getattr(config, 'CLOUD_TIMEOUT', 5)

        resp = requests.post(url, json=payload, headers=headers, timeout=timeout)
        if 200 <= resp.status_code < 300:
            return True
        else:
            print(f"上报失败，HTTP {resp.status_code}: {resp.text}")
            return False
    except Exception as e:
        print(f"发送到云端时发生异常: {e}")
        return False


def enqueue_unsent(timestamp, temperature, humidity):
    """将未发送的数据追加到本地队列文件（JSON Lines）"""
    try:
        queue_file = getattr(config, 'CLOUD_QUEUE_FILE', 'unsent_queue.jsonl')
        entry = {
            'time': timestamp,
            'temperature': round(float(temperature), 1),
            'humidity': round(float(humidity), 1)
        }
        with open(queue_file, 'a', encoding='utf-8') as qf:
            qf.write(json.dumps(entry, ensure_ascii=False) + '\n')
    except Exception as e:
        print(f"将未发送数据写入队列失败: {e}")


def resend_unsent():
    """尝试重发本地队列中的未发送数据，成功则从队列中移除"""
    queue_file = getattr(config, 'CLOUD_QUEUE_FILE', 'unsent_queue.jsonl')
    if not os.path.exists(queue_file):
        return

    tmp_file = queue_file + '.tmp'
    try:
        with open(queue_file, 'r', encoding='utf-8') as qf, open(tmp_file, 'w', encoding='utf-8') as tf:
            for line in qf:
                line = line.strip()
                if not line:
                    continue
                try:
                    entry = json.loads(line)
                    ok = send_to_cloud(entry.get('time'), entry.get('temperature'), entry.get('humidity'))
                    if not ok:
                        tf.write(json.dumps(entry, ensure_ascii=False) + '\n')
                except Exception as e:
                    print(f"解析队列行失败，保留：{e}")
                    tf.write(line + '\n')

        # 用临时文件替换原队列文件
        os.replace(tmp_file, queue_file)
    except Exception as e:
        print(f"重发未发送数据时发生错误: {e}")
        if os.path.exists(tmp_file):
            os.remove(tmp_file)

def main():
    print("环境数据采集程序启动")
    print(f"传感器：DHT11 (GPIO {SENSOR_PIN})")
    print(f"采集间隔：{INTERVAL} 秒")
    print(f"数据文件：{CSV_FILE}")
    print("按 Ctrl+C 停止程序\n")

    # 初始化传感器
    dht = adafruit_dht.DHT11(SENSOR_PIN)

    # 确保数据文件存在并包含表头
    initialize_csv()

    # 启动时尝试重发未发送的数据
    try:
        resend_unsent()
    except Exception:
        pass

    # 记录上次保存的状态（用于决定是否需要写入）
    last_saved_temp = None
    last_saved_humidity = None
    last_saved_time = 0

    save_max_age = getattr(config, 'SAVE_MAX_AGE_SECONDS', 600)

    try:
        while True:
            # 读取传感器数据
            temperature, humidity = read_sensor(dht)

            # 获取当前时间戳（字符串与浮点时间）
            timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            now = time.time()

            if temperature is not None and humidity is not None:
                # 四舍五入到一位小数，与存储格式一致
                rounded_t = round(float(temperature), 1)
                rounded_h = round(float(humidity), 1)

                # 决定是否需要保存：首次保存、数值变化或超过最大间隔
                should_save = False
                if last_saved_temp is None:
                    should_save = True
                elif rounded_t != last_saved_temp or rounded_h != last_saved_humidity:
                    should_save = True
                elif now - last_saved_time >= save_max_age:
                    should_save = True

                # 打印当前读取（用于监控），仅在真正保存时打印保存/上报信息
                print(f"[{timestamp}] 温度：{rounded_t:.1f}℃  湿度：{rounded_h:.1f}%")

                if should_save:
                    append_data(timestamp, rounded_t, rounded_h)
                    print(f"[{timestamp}] 已保存到本地")

                    # 尝试上报到云端，失败则入列
                    try:
                        sent = send_to_cloud(timestamp, rounded_t, rounded_h)
                        if sent:
                            print(f"[{timestamp}] 上报云端成功")
                            # 网络恢复了，顺带排空本地队列
                            try:
                                resend_unsent()
                            except Exception:
                                pass
                        else:
                            print(f"[{timestamp}] 上报云端失败，写入本地队列")
                            enqueue_unsent(timestamp, rounded_t, rounded_h)
                    except Exception as e:
                        print(f"上报过程中发生异常，写入本地队列：{e}")
                        enqueue_unsent(timestamp, rounded_t, rounded_h)

                    # 更新上次保存状态
                    last_saved_temp = rounded_t
                    last_saved_humidity = rounded_h
                    last_saved_time = now
                else:
                    # 未满足保存条件，仅打印调试信息
                    print(f"[{timestamp}] 与上次保存无变化，跳过写入")
            else:
                # 读取失败：记录警告，继续运行
                print(f"[{timestamp}] 传感器读取失败，跳过本次采集")

            # 等待下一个采集周期
            time.sleep(INTERVAL)

    except KeyboardInterrupt:
        print("\n用户中断，程序退出")
    finally:
        # 释放 GPIO 资源
        dht.exit()
        sys.exit(0)

if __name__ == "__main__":
    main()