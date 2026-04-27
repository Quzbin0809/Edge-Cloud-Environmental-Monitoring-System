#!/usr/bin/python3
# -*- coding: utf-8 -*-
"""
环境监控系统 - 主界面
使用Streamlit构建实时监控界面
"""

import streamlit as st
import time
import config
from data_handler import DataHandler
import ui_components

# ========== 页面配置 ==========
st.set_page_config(
    page_title=config.PAGE_TITLE,
    page_icon=config.PAGE_ICON,
    layout="wide",
    initial_sidebar_state="expanded"
)

# 注入页面级别 CSS 以统一 Streamlit 文本字体（优先 Microsoft YaHei/SimHei）
st.markdown(
    """
    <style>
    * {font-family: 'Microsoft YaHei', 'SimHei', 'Noto Sans CJK SC', sans-serif;}
    </style>
    """,
    unsafe_allow_html=True
)

# 确保 Matplotlib 使用相同的字体
try:
    ui_components.ensure_font()
except Exception:
    # 忽略字体设置失败，保持默认
    pass

# ========== 初始化 ==========
# 初始化数据处理器
data_handler = DataHandler()

# 初始化session_state
if 'last_refresh_time' not in st.session_state:
    st.session_state.last_refresh_time = time.time()

if 'auto_refresh' not in st.session_state:
    st.session_state.auto_refresh = True

# ========== 侧边栏 ==========
st.sidebar.title("⚙️ 控制面板")

# 自动刷新开关
st.session_state.auto_refresh = st.sidebar.checkbox(
    "启用自动刷新",
    value=st.session_state.auto_refresh
)

if st.session_state.auto_refresh:
    st.sidebar.info(f"每 {config.REFRESH_INTERVAL} 秒自动刷新")

st.sidebar.markdown("---")

# 为每个传感器创建阈值控制滑块
thresholds = {}
for sensor_key in config.get_sensor_keys():
    sensor_config = config.get_sensor_config(sensor_key)
    min_threshold, max_threshold = ui_components.create_sidebar_controls(
        sensor_key, sensor_config
    )
    thresholds[sensor_key] = {
        'min': min_threshold,
        'max': max_threshold
    }

# 统一保存按钮（仅当用户点击时保存所有 pending 的阈值）
ui_components.render_save_button_and_handle()

# 手动刷新按钮
if st.sidebar.button("🔄 立即刷新", use_container_width=True):
    st.rerun()

# ========== 主标题 ==========
st.title(f"{config.PAGE_ICON} {config.PAGE_TITLE}")
st.markdown("---")

# ========== 顶部区域：当前值和状态 ==========
st.subheader("📊 实时数据")

# 获取所有传感器的数据
all_data = data_handler.get_all_sensor_data(num_points=config.MAX_HISTORY_POINTS)

# 创建列来显示每个传感器的指标卡片
top_cols = st.columns(len(config.get_sensor_keys()))

for idx, sensor_key in enumerate(config.get_sensor_keys()):
    sensor_config = config.get_sensor_config(sensor_key)
    sensor_data = all_data.get(sensor_key, {})
    current_value = sensor_data.get('current')
    stats = sensor_data.get('stats', {})

    with top_cols[idx]:
        ui_components.display_metric_card(
            sensor_key, current_value, stats, sensor_config
        )

# 状态指示器
st.markdown("### 📍 系统状态")
status_cols = st.columns(len(config.get_sensor_keys()))

for idx, sensor_key in enumerate(config.get_sensor_keys()):
    sensor_config = config.get_sensor_config(sensor_key)
    sensor_data = all_data.get(sensor_key, {})
    current_value = sensor_data.get('current')

    with status_cols[idx]:
        ui_components.display_status_badge(
            current_value,
            thresholds[sensor_key]['min'],
            thresholds[sensor_key]['max'],
            sensor_config
        )

st.markdown("---")

# ========== 中间区域：仪表盘 ==========
st.subheader("🎯 实时仪表")

gauge_cols = st.columns(len(config.get_sensor_keys()))

for idx, sensor_key in enumerate(config.get_sensor_keys()):
    sensor_config = config.get_sensor_config(sensor_key)
    sensor_data = all_data.get(sensor_key, {})
    current_value = sensor_data.get('current', 0)

    with gauge_cols[idx]:
        gauge_fig = ui_components.create_gauge(
            current_value,
            sensor_config,
            thresholds[sensor_key]['min'],
            thresholds[sensor_key]['max']
        )
        st.pyplot(gauge_fig)

st.markdown("---")

# ========== 底部区域：趋势图表 ==========
st.subheader("📈 历史趋势")

for sensor_key in config.get_sensor_keys():
    sensor_config = config.get_sensor_config(sensor_key)

    # 读取历史数据
    times, values = data_handler.read_historical_data(
        sensor_key,
        num_points=config.MAX_HISTORY_POINTS
    )

    if times and values:
        # 创建趋势图（Matplotlib 返回 fig）
        chart_fig = ui_components.create_trend_chart(
            times,
            values,
            sensor_config,
            thresholds[sensor_key]['min'],
            thresholds[sensor_key]['max']
        )
        # 使用 st.pyplot 展示 Matplotlib Figure
        st.pyplot(chart_fig)
    else:
        st.warning(f"暂无{sensor_config['name']}历史数据")

# ========== 页脚信息 ==========
st.markdown("---")
col1, col2, col3 = st.columns(3)

with col1:
    st.caption(f"📁 数据文件: {config.DATA_FILE}")

with col2:
    st.caption(f"🔄 刷新间隔: {config.REFRESH_INTERVAL}秒")

with col3:
    current_time = time.strftime("%Y-%m-%d %H:%M:%S")
    st.caption(f"🕐 更新时间: {current_time}")

# ========== 自动刷新逻辑 ==========
if st.session_state.auto_refresh:
    # 检查是否到达刷新时间
    current_time = time.time()
    elapsed_time = current_time - st.session_state.last_refresh_time

    if elapsed_time >= config.REFRESH_INTERVAL:
        st.session_state.last_refresh_time = current_time
        time.sleep(0.1)  # 短暂延迟确保状态保存
        st.rerun()
    else:
        # 显示倒计时
        remaining = config.REFRESH_INTERVAL - elapsed_time
        st.sidebar.caption(f"下次刷新: {remaining:.1f}秒")
        time.sleep(1)
        st.rerun()
