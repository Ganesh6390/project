"""Modules 1 and 6: upload handling, FastAPI endpoints, WebSocket streaming."""
import asyncio
import base64
import uuid
from pathlib import Path

import cv2
import pandas as pd
from fastapi import FastAPI, File, HTTPException, UploadFile, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from detector import TrafficAnalyzer

BASE = Path(__file__).parent
UPLOADS, REPORTS = BASE / "uploads", BASE / "reports"
UPLOADS.mkdir(exist_ok=True)
REPORTS.mkdir(exist_ok=True)
ALLOWED = {".mp4", ".avi", ".mov", ".mkv", ".webm"}
MAX_BYTES = 200 * 1024 * 1024
jobs = {}

app = FastAPI(title="Traffic Analysis System")
app.mount("/static", StaticFiles(directory=BASE / "static"), name="static")


@app.get("/")
def home():
    return FileResponse(BASE / "static" / "index.html")


@app.post("/upload")
async def upload(file: UploadFile = File(...)):
    ext = Path(file.filename).suffix.lower()
    if ext not in ALLOWED:
        raise HTTPException(400, "Please upload a video file (mp4, avi, mov, mkv, webm).")
    job = uuid.uuid4().hex
    path = UPLOADS / f"{job}{ext}"
    size = 0
    with path.open("wb") as out:
        while chunk := await file.read(1 << 20):
            size += len(chunk)
            if size > MAX_BYTES:
                out.close()
                path.unlink()
                raise HTTPException(413, "File is larger than 200 MB.")
            out.write(chunk)
    jobs[job] = path
    return {"job_id": job}


def next_frame(cap, analyzer):
    ok, frame = cap.read()
    if not ok:
        return None
    frame, row = analyzer.process(frame)
    jpg = cv2.imencode(".jpg", frame)[1]
    return {**row, "image": base64.b64encode(jpg).decode()}


@app.websocket("/ws/{job}")
async def stream(ws: WebSocket, job: str):
    await ws.accept()
    path = jobs.pop(job, None)
    if path is None:
        await ws.close(code=1008)
        return
    cap = cv2.VideoCapture(str(path))
    try:
        analyzer = await asyncio.to_thread(TrafficAnalyzer, cap.get(cv2.CAP_PROP_FPS))
        while data := await asyncio.to_thread(next_frame, cap, analyzer):
            await ws.send_json({"type": "frame", **data})
        if not analyzer.rows:
            await ws.send_json({"type": "error", "message": "Could not read this video."})
        else:
            pd.DataFrame(analyzer.rows).to_csv(REPORTS / f"{job}.csv", index=False)
            await ws.send_json({"type": "summary", "stats": analyzer.summary(),
                                "report": f"/report/{job}"})
        await ws.close()
    except WebSocketDisconnect:
        pass
    finally:
        cap.release()
        path.unlink(missing_ok=True)


@app.get("/report/{job}")
def report(job: str):
    path = REPORTS / f"{Path(job).name}.csv"
    if not path.exists():
        raise HTTPException(404, "Report not found.")
    return FileResponse(path, filename="traffic_report.csv")
