#!/usr/bin/python3
# -*- coding: utf-8 -*-
"""
Streamlit 前端（数据库优先，CSV 回退）
将原有的 Streamlit 界面复制到此文件，并在数据读取处优先使用 backend.db 中的数据。
如果后端不可用或侧边栏开关关闭，则回退到读取本地 CSV（config.DATA_FILE）。
"""

import os
import sys
import time
import traceback

# 确保能导入到项目根目录的模块（如 backend, config）
ROOT = os.path.dirname(os.path.dirname(__file__))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import streamlit as st
import config
import ui_components
import numpy as np

USE_DB_DEFAULT = True


def try_import_backend_db():
    try:
        from backend import db as backend_db
        return backend_db
    except Exception:
        return None


def fetch_history_from_db(backend_db, sensor_key, num_points=None):
    try:
        limit = num_points or config.MAX_HISTORY_POINTS
        rows = backend_db.query_latest(limit=limit)
        # rows are newest-first; reverse to oldest-first for plotting
        rows = list(reversed(rows))
        times = [r.get('time') for r in rows]
        values = [r.get(sensor_key) for r in rows]
        return times, values
    except Exception:
        traceback.print_exc()
        return [], []


def fetch_latest_from_db(backend_db, sensor_key):
    try:
        rows = backend_db.query_latest(limit=1)
        if not rows:
            return None
        latest = rows[0]
        return latest.get(sensor_key)
    except Exception:
        traceback.print_exc()
        return None


def compute_stats(values):
    vals = [v for v in values if v is not None]
    if not vals:
        return {'mean': 0, 'min': 0, 'max': 0, 'std': 0}
    arr = np.array(vals, dtype=float)
    return {
        'mean': float(np.mean(arr)),
        'min': float(np.min(arr)),
        'max': float(np.max(arr)),
        'std': float(np.std(arr, ddof=0))
    }


def fetch_all_sensor_data(use_db: bool, num_points: int = None):
    result = {}
    backend_db = None
    if use_db:
        backend_db = try_import_backend_db()

    for sensor_key in config.get_sensor_keys():
        current_value = None
        stats = {'mean': 0, 'min': 0, 'max': 0, 'std': 0}

        if backend_db:
            # try DB
            try:
                # latest
                current_value = fetch_latest_from_db(backend_db, sensor_key)
                # history
                _, values = fetch_history_from_db(backend_db, sensor_key, num_points=num_points)
                stats = compute_stats(values)
            except Exception:
                traceback.print_exc()
                # fall through to CSV below

        if current_value is None or stats['mean'] == 0:
            # fallback to CSV file
            try:
                import pandas as pd
                data = pd.read_csv(config.DATA_FILE)
                if sensor_key in data.columns and len(data) > 0:
                    current_value = float(data[sensor_key].iloc[-1])
                    if num_points:
                        data = data.tail(num_points)
                    values = data[sensor_key].dropna().tolist()
                    stats = compute_stats(values)
            except Exception:
                # keep defaults if CSV read fails
                pass

        result[sensor_key] = {
            'current': current_value,
            'stats': stats
        }

    return result


def read_historical_data(sensor_key: str, use_db: bool, num_points: int = None):
    backend_db = None
    if use_db:
        backend_db = try_import_backend_db()

    if backend_db:
        times, values = fetch_history_from_db(backend_db, sensor_key, num_points=num_points)
        if times and values:
            return times, values

    # CSV fallback
    try:
        import pandas as pd
        data = pd.read_csv(config.DATA_FILE)
        if sensor_key not in data.columns:
            return [], []
        if num_points:
            data = data.tail(num_points)
        times = data['time'].tolist() if 'time' in data.columns else list(range(len(data)))
        values = data[sensor_key].tolist()
        return times, values
    except Exception:
        return [], []


def main():
    # 页面配置
    st.set_page_config(
        page_title=config.PAGE_TITLE,
        page_icon=config.PAGE_ICON,
        layout="wide",
        initial_sidebar_state="expanded"
    )

    # 注入字体样式
    st.markdown(
        """
        <style>
        * {font-family: 'Microsoft YaHei', 'SimHei', 'Noto Sans CJK SC', sans-serif;}
        </style>
        """,
        unsafe_allow_html=True
    )

    try:
        ui_components.ensure_font()
    except Exception:
        pass

    # 侧边栏控制
    st.sidebar.title("⚙️ 控制面板")
    if 'auto_refresh' not in st.session_state:
        st.session_state.auto_refresh = True
    if 'use_backend_db' not in st.session_state:
        st.session_state.use_backend_db = USE_DB_DEFAULT

    st.session_state.auto_refresh = st.sidebar.checkbox("启用自动刷新", value=st.session_state.auto_refresh)
    st.session_state.use_backend_db = st.sidebar.checkbox("使用后端数据库（优先）", value=st.session_state.use_backend_db)

    if st.session_state.auto_refresh:
        st.sidebar.info(f"每 {config.REFRESH_INTERVAL} 秒自动刷新")

    st.sidebar.markdown("---")

    # 阈值控件
    thresholds = {}
    for sensor_key in config.get_sensor_keys():
        sensor_config = config.get_sensor_config(sensor_key)
        min_threshold, max_threshold = ui_components.create_sidebar_controls(sensor_key, sensor_config)
        thresholds[sensor_key] = {'min': min_threshold, 'max': max_threshold}

    ui_components.render_save_button_and_handle()

    if st.sidebar.button("🔄 立即刷新", use_container_width=True):
        st.rerun()

    # 主体
    st.title(f"{config.PAGE_ICON} {config.PAGE_TITLE}")
    st.markdown("---")

    st.subheader("📊 实时数据")

    all_data = fetch_all_sensor_data(use_db=st.session_state.use_backend_db, num_points=config.MAX_HISTORY_POINTS)

    top_cols = st.columns(len(config.get_sensor_keys()))
    for idx, sensor_key in enumerate(config.get_sensor_keys()):
        sensor_config = config.get_sensor_config(sensor_key)
        sensor_data = all_data.get(sensor_key, {})
        current_value = sensor_data.get('current')
        stats = sensor_data.get('stats', {})
        with top_cols[idx]:
            ui_components.display_metric_card(sensor_key, current_value, stats, sensor_config)

    st.markdown("### 📍 系统状态")
    status_cols = st.columns(len(config.get_sensor_keys()))
    for idx, sensor_key in enumerate(config.get_sensor_keys()):
        sensor_config = config.get_sensor_config(sensor_key)
        sensor_data = all_data.get(sensor_key, {})
        current_value = sensor_data.get('current')
        with status_cols[idx]:
            ui_components.display_status_badge(current_value, thresholds[sensor_key]['min'], thresholds[sensor_key]['max'], sensor_config)

    st.markdown("---")
    st.subheader("🎯 实时仪表")
    gauge_cols = st.columns(len(config.get_sensor_keys()))
    for idx, sensor_key in enumerate(config.get_sensor_keys()):
        sensor_config = config.get_sensor_config(sensor_key)
        sensor_data = all_data.get(sensor_key, {})
        current_value = sensor_data.get('current', 0)
        with gauge_cols[idx]:
            gauge_fig = ui_components.create_gauge(current_value, sensor_config, thresholds[sensor_key]['min'], thresholds[sensor_key]['max'])
            st.pyplot(gauge_fig)

    st.markdown("---")
    st.subheader("📈 历史趋势")
    for sensor_key in config.get_sensor_keys():
        sensor_config = config.get_sensor_config(sensor_key)
        times, values = read_historical_data(sensor_key, use_db=st.session_state.use_backend_db, num_points=config.MAX_HISTORY_POINTS)
        if times and values:
            chart_fig = ui_components.create_trend_chart(times, values, sensor_config, thresholds[sensor_key]['min'], thresholds[sensor_key]['max'])
            st.pyplot(chart_fig)
        else:
            st.warning(f"暂无{sensor_config['name']}历史数据")

    st.markdown("---")
    col1, col2, col3 = st.columns(3)
    with col1:
        source = '后端数据库' if st.session_state.use_backend_db else config.DATA_FILE
        st.caption(f"📁 数据源: {source}")
    with col2:
        st.caption(f"🔄 刷新间隔: {config.REFRESH_INTERVAL}秒")
    with col3:
        current_time = time.strftime("%Y-%m-%d %H:%M:%S")
        st.caption(f"🕐 更新时间: {current_time}")

    # 自动刷新逻辑
    if st.session_state.auto_refresh:
        if 'last_refresh_time' not in st.session_state:
            st.session_state.last_refresh_time = time.time()
        current_time_t = time.time()
        elapsed_time = current_time_t - st.session_state.last_refresh_time
        if elapsed_time >= config.REFRESH_INTERVAL:
            st.session_state.last_refresh_time = current_time_t
            time.sleep(0.1)
            st.rerun()
        else:
            remaining = config.REFRESH_INTERVAL - elapsed_time
            st.sidebar.caption(f"下次刷新: {remaining:.1f}秒")
            time.sleep(1)
            st.rerun()


if __name__ == '__main__':
    main()
