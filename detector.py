"""Modules 2-4: model loading, detection, traffic analysis (YOLOv8n)."""
import math
import time
import cv2
from ultralytics import YOLO

VEHICLES = {2: ("Car", (0, 255, 0)), 3: ("Motorcycle", (0, 255, 255)),
            5: ("Bus", (255, 160, 0)), 7: ("Truck", (0, 128, 255))}  # COCO ids, BGR


def density_level(count):
    if count <= 5:
        return "LOW"
    if count <= 15:
        return "MEDIUM"
    return "HIGH"


class TrafficAnalyzer:
    def __init__(self, fps):
        self.model = YOLO("yolov8n.pt")  # new per video, so track IDs start fresh
        self.video_fps = fps or 30
        self.last = {}          # track id -> (x, y, frame)
        self.passed = set()
        self.speeds = []
        self.rows = []

    def process(self, frame):
        start = time.time()
        h, w = frame.shape[:2]
        n = len(self.rows) + 1
        boxes = self.model.track(frame, persist=True, conf=0.5, iou=0.45, imgsz=640,
                                 classes=list(VEHICLES), verbose=False)[0].boxes
        ids = boxes.id.int().tolist() if boxes.id is not None else [None] * len(boxes)
        left = right = 0
        speeds, confs = [], []
        for xyxy, cls, conf, tid in zip(boxes.xyxy.tolist(), boxes.cls.int().tolist(),
                                        boxes.conf.tolist(), ids):
            x1, y1, x2, y2 = map(int, xyxy)
            cx, cy = (x1 + x2) / 2, (y1 + y2) / 2
            left += cx < w / 2
            right += cx >= w / 2
            confs.append(conf)
            if tid is not None:
                if tid in self.last:
                    px, py, pf = self.last[tid]
                    speeds.append(math.hypot(cx - px, cy - py) / (n - pf) * self.video_fps)
                    if (py - h / 2) * (cy - h / 2) < 0:  # crossed the middle line
                        self.passed.add(tid)
                self.last[tid] = (cx, cy, n)
            name, color = VEHICLES[cls]
            cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)
            cv2.putText(frame, f"{name} {conf:.0%}", (x1, max(y1 - 6, 12)),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 1)
        count = left + right
        self.speeds += speeds
        cv2.putText(frame, f"Vehicles: {count}", (20, 40), cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 255), 2)
        cv2.putText(frame, f"Density: {density_level(count)}", (20, 80), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 2)
        row = {"frame": n, "vehicles": count, "left": left, "right": right,
               "density": density_level(count),
               "avg_speed": round(sum(speeds) / len(speeds), 2) if speeds else 0,
               "confidence": round(sum(confs) / len(confs), 2) if confs else 0,
               "fps": round(1 / max(time.time() - start, 1e-6), 1)}
        self.rows.append(row)
        return frame, row

    def summary(self):
        frames = len(self.rows)
        total = sum(r["vehicles"] for r in self.rows)
        avg = total / frames if frames else 0
        return {"Total Frames": frames, "Total Detections": total,
                "Avg Objects/Frame": round(avg, 2),
                "Overall Density": density_level(round(avg)),
                "Avg Speed": f"{sum(self.speeds) / len(self.speeds) if self.speeds else 0:.2f} units",
                "Max Speed": f"{max(self.speeds, default=0):.2f} units",
                "Total Left Lane": sum(r["left"] for r in self.rows),
                "Total Right Lane": sum(r["right"] for r in self.rows),
                "Total Vehicles Passed": len(self.passed)}
