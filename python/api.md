# API 文档

本服务基于 Flask，提供视频流检测、追踪、转码等多种接口，支持 HTTP 访问。

## 目录

- [视频流检测接口（/video_stream）](#视频流检测接口videostream)
- [MJPEG 视频流接口（/streammjpg）](#mjpeg-视频流接口streammjpg)
- [FLV 视频流接口（/video_stream_flv）](#flv-视频流接口video_stream_flv)
- [自动获取流地址接口（/fetch_stream_url）](#自动获取流地址接口fetch_stream_url)
- [启动方式](#启动方式)
- [常见问题](#常见问题)

---

## 视频流检测接口 `/video_stream`

**功能**：  
对输入的视频流进行目标检测和追踪，返回带有检测框和追踪ID的 MJPEG 视频流。

**请求方式**：  
`GET /video_stream`

**请求参数**：

| 参数名        | 类型   | 是否必填 | 说明                                                         |
| ------------- | ------ | -------- | ------------------------------------------------------------ |
| tongdao_id    | string | 否       | 通道ID（可通过 `/fetch_stream_url` 获取）                    |
| stream_url    | string | 否       | 视频流地址（优先级高于 tongdao_id）                          |
| info          | string | 否       | 若为 '1'，仅返回流信息，不推流，默认 '0'                      |

**返回**：

- `info=1` 时，返回 JSON，包含流地址和通道ID。
- 其他情况，返回带检测框的 MJPEG 视频流。

**示例**：

```bash
# 获取视频流信息
curl "http://127.0.0.1:5001/video_stream?tongdao_id=123456&info=1"

# 获取带检测的视频流（可用浏览器或 VLC 打开）
http://127.0.0.1:5001/video_stream?tongdao_id=123456
```

---

## MJPEG 视频流接口 `/stream.mjpg`

**功能**：  
提供 MJPEG 视频流，供 OpenCV 或其他客户端读取。

**请求方式**：  
`GET /stream.mjpg`

**返回**：  
MJPEG 视频流。

**说明**：  
该接口默认读取本地 `http://127.0.0.1:8090/stream.mjpg`，需确保有 MJPEG 流在该端口推送。

---

## FLV 视频流接口 `/video_stream_flv`

**功能**：  
将 MJPEG 视频流实时转码为 FLV 格式，适合网页播放器或 RTMP 服务器。

**请求方式**：  
`GET /video_stream_flv`

**请求参数**：

| 参数名     | 类型   | 是否必填 | 说明                                                         |
| ---------- | ------ | -------- | ------------------------------------------------------------ |
| tongdao_id | string | 否       | 通道ID（可通过 `/fetch_stream_url` 获取）                    |
| stream_url | string | 否       | 视频流地址（优先级高于 tongdao_id）                          |

**返回**：  
FLV 视频流（`video/x-flv`）。

**示例**：

```bash
# 用 VLC 播放
vlc "http://127.0.0.1:5001/video_stream_flv?tongdao_id=123456"
```

---

## 自动获取流地址接口 `/fetch_stream_url`

**功能**：  
通过外部 API 自动获取所有设备通道的视频流地址，并写入 `device_channel_map.json`。

**请求方式**：  
`GET /fetch_stream_url`

**请求参数**：

| 参数名        | 类型   | 是否必填 | 说明                                   |
| ------------- | ------ | -------- | -------------------------------------- |
| ak            | string | 否       | 认证 AK，默认值内置                    |
| sk            | string | 否       | 认证 SK，默认值内置                    |
| api_base_url  | string | 否       | API 基础地址，默认 `http://183.222.43.187:30025` |

**返回**：  
JSON，包含所有流地址列表和写入状态。

**示例**：

```bash
curl "http://127.0.0.1:5001/fetch_stream_url"
```

---

## 启动方式

### 1. 启动 API 服务

```bash
python api.py
```

### 2. 推送公网 FLV 流为 MJPEG（可选）

可通过命令行参数指定推流：

```bash
python api.py --flv-url <公网FLV流地址>
```

---

## 常见问题

- `device_channel_map.json 未找到`  
  需先访问 `/fetch_stream_url` 自动生成，或手动创建该文件。

- **端口说明**  
  - Flask API 默认端口：`5001`
  - MJPEG 推流端口：`8090`（需有 ffmpeg 推流）

- **依赖**  
  - Python 3.x
  - Flask
  - OpenCV
  - requests
  - numpy
  - ffmpeg（需安装并配置环境变量）

---

## 其他说明

- 检测模型、权重等请参考 `detect/weights/` 目录。
- 追踪算法基于 BYTETracker。
- 支持本地视频文件、网络流、摄像头等多种输入。

---

如需进一步定制或遇到问题，请联系开发者或查阅源码注释。 

---

## 通道自动加载说明

### 新增接口 `/list_channels`

**功能**：
返回所有可用通道ID及其流地址，便于前端动态加载。

**请求方式**：
`GET /list_channels`

**返回**：
JSON 数组，每项格式：
```json
[
  {"id": "10001", "url": "..."},
  {"id": "10002", "url": "..."},
  ...
]
```

**前端用法示例**：
在 `play.html` 中，页面加载时通过如下 JS 代码动态获取通道列表：

```js
fetch('http://127.0.0.1:5001/list_channels')
  .then(res => res.json())
  .then(list => {
    select.innerHTML = '';
    list.forEach(ch => {
      const opt = document.createElement('option');
      opt.value = ch.id;
      opt.textContent = '通道 ' + ch.id;
      select.appendChild(opt);
    });
    updateStream();
  });
```

这样每次有新通道写入 device_channel_map.json 后，刷新页面即可自动显示所有可用通道，无需手动修改 HTML。

--- 