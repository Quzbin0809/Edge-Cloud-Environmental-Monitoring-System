# 环境监控系统

基于树莓派的环境温湿度监控系统，通过 DHT11 传感器采集数据，本地展示并上传至云端进行可视化。

## 系统架构

```
┌──────────────────────────────────────────────────────────────┐
│                    树莓派 (local/)                            │
│                                                              │
│  DHT11 传感器 ──> collction.py ──> environment_data.csv      │
│       (GPIO 17)      │                                       │
│                      │ HTTP POST /ingest                     │
│                      ▼                                       │
│             unsent_queue.jsonl (失败重试队列)                  │
│                                                              │
│  app_local.py ──> DataHandler ──> CSV (只读)                 │
│    (Streamlit)      │                                        │
│                     ▼                                        │
│              ui_components.py ──> 仪表盘、趋势图、状态指示     │
└──────────────────────────────────────────────────────────────┘
                        │
                        │ HTTP POST (JSON)
                        ▼
┌──────────────────────────────────────────────────────────────┐
│                    云端服务器 (backend/)                       │
│                                                              │
│  app_flask.py (Flask :5000)                                  │
│       │                                                      │
│       ├──> utils.py ──> CSV 写入                             │
│       └──> db.py ──> SQLite 写入                             │
└──────────────────────────────────────────────────────────────┘
                        │
                        │ SQLite / CSV 读取
                        ▼
┌──────────────────────────────────────────────────────────────┐
│                    Web 仪表盘 (frontend/)                      │
│                                                              │
│  app_streamilt.py (Streamlit)                                │
│       │                                                      │
│       ├──> backend/db.py ──> SQLite (首选数据源)              │
│       ├──> CSV (备选数据源)                                   │
│       └──> ui_components.py ──> 仪表盘/图表/阈值控制          │
└──────────────────────────────────────────────────────────────┘
```

## 项目结构

```
main/
├── config.py                  # 全局配置（传感器参数、路径、云端设置）
├── ui_components.py           # 共享 UI 组件（仪表盘、趋势图、阈值控制）
├── requirements.txt           # Python 依赖
├── thresholds.json            # 用户设定的报警阈值（持久化）
├── frame.md                   # 界面框架设计文档
├── SimHei.ttf                 # 中文字体文件
├── LICENSE                    # MIT 许可证
│
├── local/                     # 树莓派端代码
│   ├── collction.py           # 传感器数据采集主程序
│   ├── data_handler.py        # CSV 数据读取处理类
│   └── app_local.py           # 本地 Streamlit 仪表盘（CSV 直接读取）
│
├── backend/                   # 云端后端代码
│   ├── app_flask.py           # Flask API 服务（接收数据并存储）
│   ├── db.py                  # SQLite 数据库操作
│   └── utils.py               # CSV 写入工具
│
├── frontend/                  # Web 仪表盘代码
│   └── app_streamilt.py       # Streamlit 可视化仪表盘（DB 优先 + CSV 回退）
│
└── data/                      # 运行时数据目录
    ├── environment_data.csv   # CSV 数据文件
    └── environment_data.db    # SQLite 数据库文件
```

## 功能特性

- **传感器数据采集**：树莓派通过 DHT11 实时读取温湿度，采样间隔 5 秒
- **智能存储**：值变化或超过 10 分钟时写入 CSV，避免无效 I/O
- **云端同步**：数据实时 HTTP POST 到云端服务器，失败自动入队重试
- **双数据源仪表盘**：Web 端优先读取 SQLite 数据库，自动回退到 CSV
- **实时仪表盘**：横向条状仪表盘，超出阈值红色、正常绿色
- **趋势图表**：温湿度历史变化折线图，带阈值安全区间标注
- **阈值报警**：可调节的温湿度上下限，超出时状态指示变红
- **自动刷新**：每 5 秒自动刷新数据展示
- **阈值持久化**：用户设定的阈值保存到 `thresholds.json`，重启后自动恢复
- **中文字体支持**：内置 SimHei 字体，图表中文正常显示

## 技术栈

| 层级       | 技术                          |
| ---------- | ----------------------------- |
| 传感器驱动 | adafruit-circuitpython-dht    |
| 数据处理   | pandas, numpy                 |
| 可视化     | matplotlib                    |
| 本地界面   | Streamlit                     |
| 云端后端   | Flask                         |
| 数据存储   | CSV + SQLite                  |
| HTTP 通信  | requests                      |

## 快速开始

### 环境要求

- Python >= 3.8
- 树莓派（运行数据采集时需要，需连接 DHT11 传感器）

### 安装依赖

```bash
pip install -r requirements.txt
```

## 使用方法

### 1. 启动云端后端（服务器上运行）
首次运行时请在根目录下创建.env文件并输入服务器地址：
```bash
CLOUD_URL = "http://xxxxx:5000/ingest"
```

在服务器上启动 Flask API 服务，接收树莓派上传的数据：

```bash
cd backend
python app_flask.py
```

服务默认监听 `0.0.0.0:5000`，提供 `POST /ingest` 接口接收传感器数据。

### 2. 启动数据采集（树莓派上运行）

在树莓派上运行传感器数据采集程序（需连接 DHT11 传感器到 GPIO 17）：

```bash
cd local
python collction.py
```

程序会每 5 秒读取一次温湿度数据，保存到本地 CSV 并上传到云端。按 `Ctrl+C` 停止。

### 3. 启动 Web 仪表盘

```bash
cd frontend
streamlit run app_streamilt.py
```

启动后浏览器访问 Streamlit 提供的地址（默认 `http://localhost:8501`）。

#### 本地简易版本（仅从 CSV 读取）

```bash
cd local
streamlit run app_local.py
```

## 配置说明

所有配置项集中在 [config.py](config.py) 中：

| 配置项                | 默认值                             | 说明                           |
| --------------------- | ---------------------------------- | ------------------------------ |
| `SENSORS`             | 温度 (0-40°C)、湿度 (0-100%)        | 传感器定义，含阈值和仪表盘范围 |
| `DATA_DIR`            | `./data/`                          | 数据文件存储目录               |
| `REFRESH_INTERVAL`    | 5                                  | 采集/刷新间隔（秒）            |
| `MAX_HISTORY_POINTS`  | 100                                | 趋势图最大历史数据点数         |
| `SAVE_MAX_AGE_SECONDS`| 600                                | 数据未变化时强制写入间隔（秒） |
| `CLOUD_ENABLED`       | `True`                             | 是否启用云端上传               |
| `CLOUD_URL`           | `http://xxxxx:5000/ingest`         | 云端接收数据的 URL             |
| `CLOUD_TIMEOUT`       | 5                                  | 云端请求超时（秒）             |

## 数据格式

传感器数据在 CSV 和云端传输中使用统一的 JSON 格式：

```json
{
  "time": "2026-04-26 14:30:00",
  "temperature": 25.5,
  "humidity": 60.0
}
```

## 数据流

1. **采集**：`collction.py` 通过 DHT11 传感器读取温湿度
2. **本地存储**：数据变化时写入 `data/environment_data.csv`
3. **云端上传**：通过 HTTP POST 发送 JSON 到 `POST /ingest`
4. **失败重试**：上传失败的数据缓存到 `unsent_queue.jsonl`，下次启动重试
5. **云端接收**：`app_flask.py` 接收数据，同时写入 CSV 和 SQLite
6. **可视化展示**：`app_streamilt.py` 从 SQLite（首选）或 CSV（回退）读取数据，渲染仪表盘和趋势图

## 许可证

本项目基于 MIT License 开源，详见 [LICENSE](LICENSE)。
