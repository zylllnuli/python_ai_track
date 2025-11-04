from flask import Flask, Response, request, jsonify, stream_with_context
import cv2
import numpy as np
import re
import uuid
import sys
import os
import socket
import requests
import time
import json
import subprocess

# 添加检测和追踪模块路径
sys.path.append(os.path.join(os.path.dirname(__file__), 'detect'))
from detect.infer import YoloDetector
from tracker.byte_tracker import BYTETracker

app = Flask(__name__)

try:
    json_path = os.path.join(os.path.dirname(__file__), "device_channel_map.json")
    with open(json_path, "r", encoding="utf-8") as f:
        device_channel_map = json.load(f)
except FileNotFoundError:
    raise FileNotFoundError("device_channel_map.json 未找到，请先运行 smart_stream_detector.py 生成该文件！")

# 删除鉴权相关函数和变量

def extract_device_channel_id(stream_url):
    match = re.search(r'@(\d+)\.live\.flv', stream_url)
    if match:
        return match.group(1)
    return None

def gen_annotated_stream(stream_url):
    # 初始化YOLO检测器
    model_path = os.path.join(os.path.dirname(__file__), 'detect', 'weights', 'model.plan')
    yolo = YoloDetector(trt_plan=model_path, gpu_id=0)
    print('AI检测已调用')
    # 初始化追踪器
    class Args:
        track_thresh = 0.5
        track_buffer = 30
        match_thresh = 0.8
        aspect_ratio_thresh = 1.6
        min_box_area = 10
        mot20 = False
    tracker = BYTETracker(Args(), frame_rate=25)
    cap = cv2.VideoCapture(stream_url)
    frame_count = 0
    while cap.isOpened():
        ret, frame = cap.read()
        if not ret:
            break
        frame_count += 1
        # AI检测和追踪
        detect_res = yolo.inference(frame)
        online_targets = []
        if detect_res is not None and len(detect_res) > 0:
            classes = (detect_res[:, 5]).astype(np.int32)
            valid = np.ones_like(classes, dtype=bool)  # 不过滤类别，全部画框
            track_input = detect_res[valid]
            online_targets = tracker.update(track_input)
        # 画框和ID（加粗红色，字体加大）
        for t in online_targets:
            x1, y1, w, h = t.tlwh
            color = (0, 0, 255)  # 红色
            cv2.rectangle(frame, (int(x1), int(y1)), (int(x1 + w), int(y1 + h)), color, 4)  # 线宽4
            cv2.putText(frame, str(int(t.track_id)), (int(x1), int(y1) - 10), cv2.FONT_HERSHEY_SIMPLEX, 1.2, (0, 255, 255), 3)  # 字体大、加粗
        # 左上角帧数和追踪数
        cv2.putText(frame, f'frame: {frame_count} tracked: {len(online_targets)}',
                    (0, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 255), 2, cv2.LINE_AA)
        ret, jpeg = cv2.imencode('.jpg', frame)
        if not ret:
            continue
        yield (b'--frame\r\n'
               b'Content-Type: image/jpeg\r\n\r\n' + jpeg.tobytes() + b'\r\n')
    cap.release()

DEFAULT_VIDEO_PATH = os.path.join(os.path.dirname(__file__), "img", "video1.mp4")

@app.route('/video_stream')
def video_stream():
    tongdao_id = request.args.get('tongdao_id')
    stream_url = request.args.get('stream_url')
    info_only = request.args.get('info', '0')
    # 优先使用 stream_url
    if not stream_url and tongdao_id:
        stream_url = device_channel_map.get(tongdao_id)
    # 如果都没有，默认本地视频文件
    if not stream_url:
        stream_url = DEFAULT_VIDEO_PATH
        tongdao_id = 'local_default'
    print(f"[video_stream] 当前推理视频流地址: {stream_url}")
    if info_only == '1':
        return jsonify({
            "status": "ok",
            "stream_url": stream_url,
            "tongdao_id": tongdao_id
        })
    return Response(gen_annotated_stream(stream_url),
                    mimetype='multipart/x-mixed-replace; boundary=frame')

# MJPEG 服务端（供 OpenCV 读取）
@app.route('/stream.mjpg')
def mjpeg_stream():
    def gen():
        cap = cv2.VideoCapture("http://127.0.0.1:8090/stream.mjpg")
        while True:
            ret, frame = cap.read()
            if not ret:
                break
            ret, jpeg = cv2.imencode('.jpg', frame)
            if not ret:
                continue
            yield (b'--frame\r\n'
                   b'Content-Type: image/jpeg\r\n\r\n' + jpeg.tobytes() + b'\r\n')
        cap.release()
    return Response(gen(), mimetype='multipart/x-mixed-replace; boundary=frame')

@app.route('/video_stream_flv')
def video_stream_flv():
    tongdao_id = request.args.get('tongdao_id')
    stream_url = request.args.get('stream_url')
    # 优先使用 stream_url
    if not stream_url and tongdao_id:
        stream_url = device_channel_map.get(tongdao_id)
    if not stream_url:
        return 'No stream_url or tongdao_id provided', 400
    # MJPEG 流地址（本地 Flask 输出的 MJPEG）
    mjpeg_url = f'http://127.0.0.1:5001/video_stream?tongdao_id={tongdao_id}' if not stream_url.startswith('http') else stream_url
    # ffmpeg 命令：MJPEG 转 FLV，强制帧率 10fps，添加静音音轨
    ffmpeg_cmd = [
        'ffmpeg', '-f', 'mjpeg', '-r', '10', '-i', mjpeg_url,
        '-f', 'lavfi', '-i', 'anullsrc=channel_layout=stereo:sample_rate=44100',
        '-shortest',
        '-c:v', 'libx264', '-c:a', 'aac',
        '-f', 'flv', '-preset', 'veryfast', '-tune', 'zerolatency', '-movflags', 'faststart', 'pipe:1'
    ]
    def generate():
        with subprocess.Popen(ffmpeg_cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, bufsize=10**8) as proc:
            try:
                while True:
                    data = proc.stdout.read(4096)
                    if not data:
                        break
                    yield data
            finally:
                proc.terminate()
    return Response(stream_with_context(generate()), mimetype='video/x-flv')

@app.route('/fetch_stream_url')
def fetch_stream_url():
    """
    用于通过外部API自动获取视频流地址，并写入 device_channel_map.json。
    请求参数：ak, sk, api_base_url（可选，默认183.222.43.187:30025）
    返回：json，包含流地址列表
    """
    ak = request.args.get('ak', '6864c5ec821adce07b58f209')
    sk = request.args.get('sk', 'c09c42e18f83b68ed4cec702aae3b1f')
    api_base_url = request.args.get('api_base_url', 'http://183.222.43.187:30025')
    # 1. 获取token
    resp = requests.post(f"{api_base_url}/apiAuth", json={"ak": ak, "sk": sk})
    token = resp.json().get("data")
    headers = {"token": token}

    # 4. 获取设备通道列表
    channels = requests.get(f"{api_base_url}/flowmedia/smv/deviceChannelExt/all", params={"customType": custom_type, "dirId": dir_id}, headers=headers).json()["data"]
    if not channels:
        return {"error": "No channels found"}
    # 5. 获取每个通道的流地址，并写入 device_channel_map.json
    stream_list = []
    device_channel_map = {}
    for ch in channels:
        device_channel_id = str(ch["deviceChannelId"])
        channel_name = ch.get("channelName", "")
        stream_info = requests.get(
            f"{api_base_url}/flowmedia/smv/deviceChannel/streamUrl",
            params={"id": device_channel_id, "streamType": 0, "isWlan": "true"},
            headers=headers
        ).json().get("data", {})
        video_preview = stream_info.get("videoPreviewDto", {})
        # 优先用 httpFlvUrl，没有就用 rtspUrl
        stream_url = video_preview.get("httpFlvUrl") or video_preview.get("rtspUrl") or video_preview.get("rtmpUrl")
        if stream_url:
            device_channel_map[device_channel_id] = stream_url
        stream_list.append({
            "channelName": channel_name,
            "deviceChannelId": device_channel_id,
            "httpFlvUrl": video_preview.get("httpFlvUrl"),
            "rtspUrl": video_preview.get("rtspUrl"),
            "rtmpUrl": video_preview.get("rtmpUrl")
        })
    # 写入 device_channel_map.json
    json_path = os.path.join(os.path.dirname(__file__), "device_channel_map.json")
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(device_channel_map, f, ensure_ascii=False, indent=2)
    return jsonify({"streams": stream_list, "msg": "已写入 device_channel_map.json"})

@app.route('/list_channels')
def list_channels():
    json_path = os.path.join(os.path.dirname(__file__), "device_channel_map.json")
    with open(json_path, "r", encoding="utf-8") as f:
        device_channel_map = json.load(f)
    return jsonify([
        {"id": k, "url": v}
        for k, v in device_channel_map.items()
    ])

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="YOLO API Server & FFmpeg FLV Pusher")
    parser.add_argument('--push-flv', action='store_true', help='推送本地视频为flv流到本地rtmp服务器')
    parser.add_argument('--video', type=str, default='TensorRT-YOLO11-main/python/img/video1.mp4', help='本地视频文件路径')
    parser.add_argument('--rtmp-url', type=str, default='rtmp://localhost/live/stream', help='推流目标rtmp地址')
    parser.add_argument('--flv-url', type=str, default='https://liushi.aiwebrtc.com/media//live/51010400551327000008@51010400551327000008.live.flv', help='公网FLV流地址')
    args = parser.parse_args()

    # 启动 ffmpeg 实时转 MJPEG HTTP 流
    ffmpeg_cmd = [
        'ffmpeg', '-re', '-i', args.flv_url,
        '-f', 'mjpeg', '-q:v', '5', 'http://127.0.0.1:8090/stream.mjpg'
    ]
    print(f"[FFmpeg] 正在转码公网FLV流为MJPEG: {args.flv_url} -> http://127.0.0.1:8090/stream.mjpg")
    ffmpeg_proc = subprocess.Popen(ffmpeg_cmd)

    try:
        def print_api_urls_after_start():
            import time
            time.sleep(2)
            print("可用视频流及API访问地址：")
            for device_channel_id, origin_url in device_channel_map.items():
                api_url = f"http://127.0.0.1:5001/video_stream?tongdao_id={device_channel_id}"
                print(f"通道ID: {device_channel_id}")
                print(f"  原视频流: {origin_url}")
                print(f"  推流视频流: {api_url}")

        import threading
        threading.Thread(target=print_api_urls_after_start, daemon=True).start()
        app.run(host='0.0.0.0', port=5001, debug=True)
    finally:
        ffmpeg_proc.terminate() 