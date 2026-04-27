#!/usr/bin/python3
# -*- coding: utf-8 -*-

import sys
print(sys.executable)

try:
    import streamlit as st
except Exception:
    # Allow importing this module in environments without Streamlit (e.g. test harness)
    st = None
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
import datetime
import matplotlib.patches as mpatches
import matplotlib.font_manager as fm
import numpy as np
import config
from typing import List, Tuple
import json
import os
from tempfile import NamedTemporaryFile


def ensure_font():
    """Ensure Matplotlib uses a suitable Chinese font available on the system.

    This function is idempotent and sets rcParams for font.family and
    font.sans-serif as well as unicode minus handling.
    """
    # Preferred fonts in order (used as fallback)
    preferred = [
        'Microsoft YaHei',
        'Microsoft YaHei UI',
        'SimHei',
        'Noto Sans CJK SC',
        'Noto Sans CJK',
        'Arial Unicode MS',
        'DejaVu Sans'
    ]

    # First try to load a bundled SimHei.ttf placed next to this module
    try:
        local_font_path = os.path.join(os.path.dirname(__file__), 'SimHei.ttf')
        if os.path.exists(local_font_path):
            try:
                # Register the font with Matplotlib
                fm.fontManager.addfont(local_font_path)
                fp = fm.FontProperties(fname=local_font_path)
                font_name = fp.get_name()
                plt.rcParams['font.family'] = 'sans-serif'
                plt.rcParams['font.sans-serif'] = [font_name]
                plt.rcParams['axes.unicode_minus'] = False
                return font_name
            except Exception as e:
                # If local font registration fails, fall back to system fonts
                print(f"ensure_font: failed to load local SimHei.ttf: {e}")
    except Exception:
        pass

    # Fall back to system-available fonts
    available = {f.name for f in fm.fontManager.ttflist}
    for name in preferred:
        if name in available:
            plt.rcParams['font.family'] = 'sans-serif'
            plt.rcParams['font.sans-serif'] = [name]
            plt.rcParams['axes.unicode_minus'] = False
            return name

    # final fallback
    plt.rcParams['font.family'] = 'sans-serif'
    plt.rcParams['font.sans-serif'] = ['DejaVu Sans']
    plt.rcParams['axes.unicode_minus'] = False
    return 'DejaVu Sans'


# Module-level helpers for thresholds persistence so they can be reused by
# multiple functions (create_sidebar_controls and render_save_button_and_handle).
def load_thresholds():
    path = os.path.join(os.path.dirname(__file__), 'thresholds.json')
    try:
        if os.path.exists(path):
            with open(path, 'r', encoding='utf-8') as f:
                return json.load(f)
    except Exception as e:
        print(f"load_thresholds error: {e}")
    return {}


def save_thresholds(th):
    path = os.path.join(os.path.dirname(__file__), 'thresholds.json')
    content = json.dumps(th, ensure_ascii=False, indent=2)
    # 尝试直接写入（覆盖）以避免在 Windows 下产生 tmp -> target 的替换权限问题
    try:
        with open(path, 'w', encoding='utf-8') as f:
            f.write(content)
        return True, path
    except Exception as e:
        # 重试一次
        try:
            with open(path, 'w', encoding='utf-8') as f:
                f.write(content)
            return True, path
        except Exception:
            # 回退到用户配置目录
            try:
                user_dir = os.path.join(os.path.expanduser('~'), '.config', 'raspberry')
                os.makedirs(user_dir, exist_ok=True)
                alt_path = os.path.join(user_dir, 'thresholds.json')
                with open(alt_path, 'w', encoding='utf-8') as f:
                    f.write(content)
                return True, alt_path
            except Exception as e3:
                print(f"save_thresholds error: {e3}")
                return False, str(e3)


def create_gauge(value: float, sensor_config: dict, min_threshold: float, max_threshold: float):
    """
    创建条形仪表（带分段背景与阈值标记） - 使用 Matplotlib 实现

    设计要点：
    - 使用 sensor_config['gauge_min'] 和 ['gauge_max'] 作为刻度范围
    - 根据 sensor_config['gauge_ranges'] 绘制背景分段颜色
    - 在背景上绘制当前值的填充条；当超出用户设置阈值时用红色表示报警
    - 绘制最小/最大阈值标记线并标注数值
    """
    # 保护性默认值
    gauge_min = sensor_config.get('gauge_min', 0)
    gauge_max = sensor_config.get('gauge_max', 100)

    # 防止非法范围
    if gauge_max == gauge_min:
        gauge_max = gauge_min + 1.0

    # 处理空值
    safe_value = gauge_min if value is None else float(value)

    # clamp value
    clamped = max(gauge_min, min(gauge_max, safe_value))

    fig, ax = plt.subplots(figsize=(6, 1.2))

    # 绘制背景分段（从 gauge_ranges）
    # 不再使用 config 中的 gauge_ranges 背景分段显示（已废弃）
    # 如果需要背景刻度色可在此处添加，但当前需求是仅基于用户阈值显示区间。

    # 绘制整个底色边框作为刻度参考
    ax.barh(0, gauge_max - gauge_min, left=gauge_min, height=0.62, fill=False, edgecolor='black', linewidth=1)

    # 绘制刻度线与标签（来自 sensor_config['gauge_ticks']，默认 5）
    try:
        ticks_count = int(sensor_config.get('gauge_ticks', 5))
    except Exception:
        ticks_count = 5
    ticks_count = max(2, min(20, ticks_count))

    tick_values = [gauge_min + i * (gauge_max - gauge_min) / (ticks_count - 1) for i in range(ticks_count)]
    for tv in tick_values:
        # 短刻度线
        ax.vlines(tv, -0.45, -0.15, colors='black', linewidth=1)
        # 刻度标签（保留一位小数）
        ax.text(tv, -0.55, f"{tv:.1f}", fontsize=8, ha='center', va='top')

    # 绘制用户设置的正常阈值区域（仅视觉高亮，不改变坐标范围）
    try:
        if min_threshold is not None and max_threshold is not None:
            ax.axvspan(min_threshold, max_threshold, ymin=0.15, ymax=0.85, color='lightgreen', alpha=0.25)
    except Exception:
        pass

    # 判断是否超出用户阈值
    in_range = True
    if (min_threshold is not None and safe_value < min_threshold) or (max_threshold is not None and safe_value > max_threshold):
        in_range = False

    fill_color = 'red' if not in_range else 'royalblue'

    # 绘制当前值填充条（在分段上方，稍厚以突出显示）
    ax.barh(0, clamped - gauge_min, left=gauge_min, height=0.45, color=fill_color, edgecolor='black', alpha=0.9)

    # 绘制阈值标记线
    if min_threshold is not None:
        ax.vlines(min_threshold, -0.4, 0.5, colors='orange', linestyles='--', linewidth=1.5)
        ax.text(min_threshold, 0.55, f"Min:{min_threshold}", color='orange', fontsize=8, ha='center', va='bottom')
    if max_threshold is not None:
        ax.vlines(max_threshold, -0.4, 0.5, colors='red', linestyles='--', linewidth=1.5)
        ax.text(max_threshold, 0.55, f"Max:{max_threshold}", color='red', fontsize=8, ha='center', va='bottom')

    # 显示当前值文本在条内部右端（若靠近右侧则左侧显示）
    txt_x = clamped
    align = 'left'
    if clamped > gauge_min + (gauge_max - gauge_min) * 0.85:
        # 太靠右则显示在左侧
        txt_x = clamped - (gauge_max - gauge_min) * 0.02
        align = 'right'

    ax.text(txt_x, 0.0, f" {sensor_config.get('name','')}: {safe_value:.1f}{sensor_config.get('unit','')}", color='white' if in_range else 'white', fontsize=9, fontweight='bold', ha=align, va='center', bbox=dict(facecolor='none', edgecolor='none'))

    # 标题
    ax.set_title(f"{sensor_config.get('name','')} ({sensor_config.get('unit','')})", fontsize=11, pad=8)

    # 坐标轴与范围
    ax.set_xlim(gauge_min, gauge_max)
    ax.set_ylim(-0.6, 0.9)
    ax.axis('off')

    plt.tight_layout()
    return fig
    


def create_trend_chart(times: List, values: List, sensor_config: dict,
                       min_threshold: float, max_threshold: float):
    """
    创建趋势折线图 - 使用 Matplotlib 实现
    """
    fig, ax = plt.subplots(figsize=(6, 3))

    is_datetime = False
    times_dt = None
    if times and values:
        # Try to convert times to datetime objects. Prefer pandas if available.
        try:
            import pandas as pd
            times_dt = pd.to_datetime(times).to_pydatetime().tolist()
            is_datetime = True
        except Exception:
            try:
                # Fallback: try to parse ISO strings or pass-through if already datetimes
                parsed = []
                for t in times:
                    if isinstance(t, datetime.datetime):
                        parsed.append(t)
                    else:
                        # try numeric -> skip
                        parsed.append(datetime.datetime.fromisoformat(str(t)))
                times_dt = parsed
                is_datetime = True
            except Exception:
                is_datetime = False

        if is_datetime:
            ax.plot(times_dt, values, color='royalblue', linewidth=2,
                    marker='o', markersize=4, label=sensor_config['name'])
        else:
            ax.plot(times, values, color='royalblue', linewidth=2,
                    marker='o', markersize=4, label=sensor_config['name'])

        # 阈值区域（仅视觉高亮，坐标范围固定）
        try:
            gmin = sensor_config.get('gauge_min', None)
            gmax = sensor_config.get('gauge_max', None)
            if min_threshold is not None and max_threshold is not None:
                ax.axhspan(min_threshold, max_threshold, color='lightgreen', alpha=0.2)
        except Exception:
            pass

        # 阈值线
        ax.axhline(y=max_threshold, color='red', linestyle='--',
                   linewidth=2, label='最大阈值')
        ax.axhline(y=min_threshold, color='orange', linestyle='--',
                   linewidth=2, label='最小阈值')

    ax.set_title(f"{sensor_config['name']}变化趋势", fontsize=12)
    ax.set_xlabel("时间")
    ax.set_ylabel(f"{sensor_config['name']} ({sensor_config['unit']})")
    ax.legend(loc='upper right', fontsize=8)
    ax.grid(True, alpha=0.3)

    # 强制使用配置的固定显示范围（gauge_min/gauge_max）以避免自动缩放
    try:
        gmin = sensor_config.get('gauge_min', None)
        gmax = sensor_config.get('gauge_max', None)
        if gmin is not None and gmax is not None:
            ax.set_ylim(gmin, gmax)
    except Exception:
        pass

    # If we have datetime x values, use HourLocator to show one label per hour
    try:
        if is_datetime and times_dt:
            ax.xaxis.set_major_locator(mdates.HourLocator(interval=1))
            ax.xaxis.set_major_formatter(mdates.DateFormatter('%H:%M'))
            fig.autofmt_xdate(rotation=30)
        else:
            plt.xticks(rotation=30, ha='right', fontsize=7)
    except Exception:
        plt.xticks(rotation=30, ha='right', fontsize=7)
    plt.tight_layout()
    return fig

def create_sidebar_controls(sensor_key: str, sensor_config: dict) -> Tuple[float, float]:
    """
    创建侧边栏的阈值控制滑块，以设置传感器的最小和最大阈值。
    
    参数:
    sensor_key: 传感器的唯一标识符
    sensor_config: 传感器配置字典，包含有关传感器的信息，例如阈值范围
    
    返回:
    min_threshold: 用户设置的最小阈值
    max_threshold: 用户设置的最大阈值
    """
    
    # helpers: load/save thresholds.json
    def load_thresholds():
        path = os.path.join(os.path.dirname(__file__), 'thresholds.json')
        try:
            if os.path.exists(path):
                with open(path, 'r', encoding='utf-8') as f:
                    return json.load(f)
        except Exception as e:
            print(f"load_thresholds error: {e}")
        return {}

    def save_thresholds(th):
        path = os.path.join(os.path.dirname(__file__), 'thresholds.json')
        content = json.dumps(th, ensure_ascii=False, indent=2)
        # 尝试直接写入（覆盖）以避免在 Windows 下产生 tmp -> target 的替换权限问题
        try:
            with open(path, 'w', encoding='utf-8') as f:
                f.write(content)
            return True, path
        except Exception as e:
            # 重试一次
            try:
                with open(path, 'w', encoding='utf-8') as f:
                    f.write(content)
                return True, path
            except Exception as e2:
                # 回退到用户配置目录
                try:
                    user_dir = os.path.join(os.path.expanduser('~'), '.config', 'raspberry')
                    os.makedirs(user_dir, exist_ok=True)
                    alt_path = os.path.join(user_dir, 'thresholds.json')
                    with open(alt_path, 'w', encoding='utf-8') as f:
                        f.write(content)
                    return True, alt_path
                except Exception as e3:
                    print(f"save_thresholds error: {e3}")
                    return False, str(e3)

    # 使用 config 中的默认阈值和刻度范围作为滑块初始/范围
    gauge_min = sensor_config.get('gauge_min', 0.0)
    gauge_max = sensor_config.get('gauge_max', 100.0)

    default_min = sensor_config.get('default_min', gauge_min)
    default_max = sensor_config.get('default_max', gauge_max)

    # 防护转换
    try:
        gauge_min = float(gauge_min)
        gauge_max = float(gauge_max)
    except Exception:
        gauge_min, gauge_max = 0.0, 100.0

    try:
        default_min = float(default_min)
    except Exception:
        default_min = gauge_min
    try:
        default_max = float(default_max)
    except Exception:
        default_max = gauge_max

    # 尝试从 thresholds.json 加载已保存的阈值，优先使用
    saved = load_thresholds()
    saved_min = None
    saved_max = None
    try:
        if sensor_key in saved:
            saved_min = float(saved[sensor_key].get('min'))
            saved_max = float(saved[sensor_key].get('max'))
    except Exception:
        saved_min = None
        saved_max = None

    # 创建滑块控件（不再自动保存到文件）
    min_threshold = st.sidebar.slider(
        f"{sensor_key} - 最小阈值",
        min_value=gauge_min,
        max_value=gauge_max,
        value=saved_min if saved_min is not None else default_min,
        step=0.1
    )

    max_threshold = st.sidebar.slider(
        f"{sensor_key} - 最大阈值",
        min_value=gauge_min,
        max_value=gauge_max,
        value=saved_max if saved_max is not None else default_max,
        step=0.1
    )

    # 将当前滑块值保存在 session_state 以便后续保存/使用
    if 'thresholds_pending' not in st.session_state:
        st.session_state['thresholds_pending'] = {}
    st.session_state['thresholds_pending'][sensor_key] = {
        'min': float(min_threshold),
        'max': float(max_threshold)
    }

    return min_threshold, max_threshold


def render_save_button_and_handle():
    """在侧边栏渲染保存按钮并处理保存动作。"""
    if 'thresholds_pending' not in st.session_state:
        st.session_state['thresholds_pending'] = {}

    if st.sidebar.button('保存当前设定阈值'):
        # 读取现有文件内容（合并）
        path = os.path.join(os.path.dirname(__file__), 'thresholds.json')
        existing = {}
        try:
            if os.path.exists(path):
                with open(path, 'r', encoding='utf-8') as f:
                    existing = json.load(f)
        except Exception:
            existing = {}

        # 合并 pending 到 existing
        for k, v in st.session_state['thresholds_pending'].items():
            existing[k] = {'min': float(v['min']), 'max': float(v['max'])}

        # 尝试保存
        ok, info = save_thresholds(existing)
        if ok:
            st.success(f"阈值已保存到: {info}")
        else:
            st.error(f"保存阈值失败: {info}")


def display_metric_card(sensor_key: str, current_value: float, stats: dict, sensor_config: dict):
    """
    在仪表板上显示传感器的指标卡片。
    
    参数:
    sensor_key: 传感器的唯一标识符
    current_value: 当前传感器值
    stats: 传感器的统计信息，例如最小值、最大值等
    sensor_config: 传感器配置字典，包含有关传感器的信息
    
    返回:
    None
    """
    
    # 显示传感器名称和当前值
    st.metric(label=sensor_config['name'], value=current_value, delta=None)

    # 显示统计信息（如有）
    if stats:
        if 'min' in stats and 'max' in stats:
            st.markdown(f"**最小值:** {stats['min']}  |  **最大值:** {stats['max']}")
        if 'average' in stats:
            st.markdown(f"**平均值:** {stats['average']}")


def display_status_badge(current_value: float, min_threshold: float, max_threshold: float, sensor_config: dict):
    """
    显示传感器状态的指示器。
    
    参数:
    current_value: 当前传感器值
    min_threshold: 最小阈值
    max_threshold: 最大阈值
    sensor_config: 传感器配置字典，包含有关传感器的信息
    
    返回:
    None
    """
    
    # 确保当前值和阈值不是 None
    if current_value is None or min_threshold is None or max_threshold is None:
        st.markdown(f"<div style='color: orange; font-size: 20px;'>{sensor_config['name']} - 状态：未知</div>", unsafe_allow_html=True)
        return
    
    if current_value < min_threshold:
        status = "❌ 状态：过低"
        color = "red"
    elif current_value > max_threshold:
        status = "❌ 状态：过高"
        color = "red"
    else:
        status = "✅ 状态：正常"
        color = "green"
    
    st.markdown(f"<div style='color: {color}; font-size: 20px;'>{sensor_config['name']} - {status}</div>", unsafe_allow_html=True)
