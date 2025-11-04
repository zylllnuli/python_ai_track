# python_ai_track

一个用于实验与构建 AI/视频流相关脚本与原型的 Python 项目。项目包含实时目标检测、目标追踪、视频流转码与简单的设备通道管理接口，便于快速将外部视频流接入并叠加 AI 结果后对外输出。

> 项目目录：`python_ai_track/`（本 README 位于其同级目录，便于团队从更高层了解与导航）

## 特性
- **AI 检测与追踪**：集成 TensorRT YOLO 检测（`detect/weights/model.plan`）与 BYTETracker 追踪，支持在视频帧上绘制检测框与追踪 ID
- **多协议输入**：支持本地视频文件、HTTP/FLV、RTSP/RTMP 等（以可被 OpenCV/FFmpeg 读取为准）
- **流式输出**：提供 MJPEG 与 FLV 两种输出形式，适配浏览器、VLC、网页播放器或 RTMP/FLV 场景
- **转码能力**：通过 ffmpeg 实现 MJPEG/FLV 之间的实时转码、添加静音音轨、设置低延迟参数
- **通道管理**：支持从外部平台自动拉取通道流地址，写入 `device_channel_map.json`，并提供通道列表接口

## 目录结构
```text
.
├─ readme.md                 # 当前文件（位于与项目同级）
└─ python_ai_track/          # 项目主目录
   ├─ src/                   # 源码与可复用模块
   ├─ notebooks/             # 交互式实验（Jupyter/VSCode）
   ├─ scripts/               # 命令行脚本与批处理
   ├─ data/                  # 本地数据（建议在 .gitignore 中忽略）
   ├─ models/                # 本地模型与权重（建议在 .gitignore 中忽略）
   ├─ tests/                 # 测试用例
   ├─ requirements.txt       # Python 依赖（如使用）
   └─ README.md              # 项目内 README（可选，若存在）

关键文件（位于 `python_ai_track/python/`）：

- `api.py`：Flask 服务主入口，提供检测/追踪输出、转码输出、通道列表与自动拉流接口
- `api.md`：接口的详细说明文档
- `detect/`：YOLO 推理实现与权重（需要 `detect/weights/model.plan`）
- `tracker/`：BYTETracker 追踪实现
```

> 实际结构以当前仓库为准，上述为推荐布局，便于团队协作与扩展。

## 环境要求
- Python 3.9+（推荐 3.10/3.11）
- pip 或 uv/poetry（任选其一进行依赖管理）
- Flask、OpenCV、numpy、requests、ffmpeg（需安装并配置到 PATH）
- 可选：CUDA/cuDNN + TensorRT（用于 `model.plan` 推理加速）

## 快速开始
```bash
# 进入项目目录
cd python_ai_track

# 创建虚拟环境（任选其一）
python -m venv .venv && source .venv/bin/activate    # macOS/Linux
# 或
python -m venv .venv; .\.venv\Scripts\Activate.ps1  # Windows PowerShell

# 安装依赖（如使用 requirements.txt）
pip install -U pip
pip install -r requirements.txt

# 运行示例脚本（视项目实际脚本而定）
python scripts/example.py
```

启动 API 服务（默认端口 5001）：

```bash
cd python_ai_track/python
python api.py
```

可选：从公网 FLV 拉流并转成 MJPEG（服务启动时会用 ffmpeg 推送到 8090）：

```bash
python api.py --flv-url <公网FLV流地址>
```

## 常见命令
- 运行单个脚本：`python scripts/<name>.py`
- 启动 Jupyter：`jupyter lab` 或 `jupyter notebook`
- 运行测试：`pytest -q`（如使用 pytest）
- 启动 Flask：`python python_ai_track/python/api.py`

## 配置与环境变量
- 在 `python_ai_track/.env` 中放置本地开发配置（API Key、路径等），并确保 `.env` 被 `.gitignore` 忽略
- 通过 `os.getenv("KEY")` 或 `dotenv` 读取配置
- 设备通道映射文件：`python_ai_track/python/device_channel_map.json`。首次可以通过接口自动生成（见下）

示例（自动生成通道映射）：

```bash
curl "http://127.0.0.1:5001/fetch_stream_url"
```

生成后可查看列表：

```bash
curl "http://127.0.0.1:5001/list_channels"
```

或获取某通道的流信息：

```bash
curl "http://127.0.0.1:5001/video_stream?tongdao_id=<ID>&info=1"
```

直接拉取带检测叠加的视频流（浏览器/VLC 打开）：

```
http://127.0.0.1:5001/video_stream?tongdao_id=<ID>
```

## 数据与模型管理建议
- 将大文件放入 `data/` 与 `models/`，并在根目录的 `.gitignore` 中忽略
- 如需共享，使用可复现的下载脚本（放在 `scripts/`），并在 README 记录数据来源与获取方式
- 检测模型文件：请将 TensorRT 计划文件放在 `python_ai_track/python/detect/weights/model.plan`

## 代码风格
- 遵循 PEP 8
- 统一使用 `ruff`/`flake8` 做静态检查（可选）
- 使用 `black`/`ruff format` 做格式化（可选）

## API 一览（来自 `python/api.py`）

- `/video_stream`：对输入流进行目标检测与追踪，返回叠加框的 MJPEG 流
  - 参数：`tongdao_id`（可选）、`stream_url`（可选，优先级更高）、`info=1` 仅返回信息
- `/stream.mjpg`：转发/提供本地 `http://127.0.0.1:8090/stream.mjpg` 的 MJPEG 流
- `/video_stream_flv`：将 MJPEG/输入流转码为 `video/x-flv` 输出（`ffmpeg` 低延迟参数、静音音轨）
- `/fetch_stream_url`：通过外部平台 API 自动拉取设备通道流地址并写入 `device_channel_map.json`
- `/list_channels`：返回所有可用通道 ID 与流地址，便于前端动态加载

更多细节、参数示例与注意事项见 `python/api.md`。

## 贡献指南
1. 为功能/修复创建新分支
2. 添加/更新必要的测试与文档
3. 发起 PR 并在描述中说明动机与变化点

## 许可证
- 如无特别说明，默认以仓库内 `LICENSE` 为准；若缺失，请根据项目需要补充

## 致谢
- 感谢所有开源库与数据集的贡献者

---
如需在该项目中新增模块或脚本，请保持目录清晰、职责单一，并在提交前简单自测，便于长期维护与复用。

