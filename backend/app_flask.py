#!/usr/bin/python3
# -*- coding: utf-8 -*-
from flask import Flask, request, jsonify
import os
import sys
import traceback

# 确保能导入到项目根目录的模块（如 config）
ROOT = os.path.dirname(os.path.dirname(__file__))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import config
from backend import db
from backend import utils

app = Flask(__name__)


@app.route('/ingest', methods=['POST'])
def ingest():
    """接收传感器数据的 HTTP 接口，JSON 格式：{time, temperature, humidity}。"""
    try:
        if not request.is_json:
            return jsonify({'error': '请求内容必须为 application/json'}), 400

        payload = request.get_json()

        # 必要字段验证
        ts = payload.get('time')
        temp = payload.get('temperature')
        hum = payload.get('humidity')

        if ts is None or temp is None or hum is None:
            return jsonify({'error': '缺少字段，必须包含 time, temperature, humidity'}), 400

        # 类型转换
        try:
            temp = float(temp)
            hum = float(hum)
        except Exception:
            return jsonify({'error': 'temperature 和 humidity 必须是数字'}), 400

        # 写入 CSV（与本地格式保持一致）
        csv_file = getattr(config, 'DATA_FILE', 'environment_data.csv')
        try:
            utils.append_csv(csv_file, ts, temp, hum)
        except Exception as e:
            # 记录但继续尝试写入数据库
            print(f"写入 CSV 失败: {e}")

        # 写入 SQLite
        try:
            db.insert_record(ts, temp, hum)
        except Exception as e:
            print(f"写入 SQLite 失败: {e}")
            traceback.print_exc()
            return jsonify({'error': '内部服务器错误，写入数据库失败'}), 500

        return jsonify({'status': 'ok'}), 201

    except Exception as e:
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500


if __name__ == '__main__':
    # 初始化数据库
    db.init_db()

    host = '0.0.0.0'
    port = int(os.environ.get('BACKEND_PORT', 5000))
    print(f"Starting backend on {host}:{port}")
    app.run(host=host, port=port)
