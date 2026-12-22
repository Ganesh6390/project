# Traffic Analysis System (YOLOv8n + FastAPI)

## Run (Windows, Python 3.10, VS Code terminal)
    python -m venv venv
    venv\Scripts\activate
    pip install -r requirements.txt
    uvicorn main:app --reload --reload-include "*.py"

Open http://127.0.0.1:8000, choose a traffic video, click "Upload & Analyze".
The first run downloads yolov8n.pt (needs internet).

## Notes
- Density: LOW 0-5, MEDIUM 6-15, HIGH more than 15 vehicles.
- Speed is in pixels per second ("units"), not km/h.
- "Left/Right Lane" means the left or right half of the frame; totals add up per-frame counts.
- "Vehicles Passed" counts tracked vehicles crossing the middle line.
