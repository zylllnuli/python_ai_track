from ultralytics import YOLO

model = YOLO("./weights/yolo11s-pose.pt")
path = model.export(format="onnx", simplify=True, device='cuda', opset=12, dynamic=False, imgsz=640)
print(f"ONNX model exported to: {path}")
