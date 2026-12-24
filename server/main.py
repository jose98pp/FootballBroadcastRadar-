from __future__ import annotations
import asyncio, json, logging
from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.staticfiles import StaticFiles
from config.settings import get_settings
from engine.pipeline import AnalysisPipeline

logging.basicConfig(level=logging.INFO)
settings = get_settings()
clients: set[WebSocket] = set()
latest = {"type": "analysis_status", "running": False, "players": [], "ball": None,
          "confidence": 0, "message": "Motor detenido."}
loop = None

async def broadcast(payload: dict):
    global latest
    latest = payload
    stale = []
    for ws in list(clients):
        try: await ws.send_json(payload)
        except Exception: stale.append(ws)
    for ws in stale: clients.discard(ws)

def publish_from_thread(payload: dict):
    if loop and not loop.is_closed():
        asyncio.run_coroutine_threadsafe(broadcast(payload), loop)

pipeline = AnalysisPipeline(settings, publish_from_thread)

@asynccontextmanager
async def lifespan(app: FastAPI):
    global loop
    loop = asyncio.get_running_loop()
    yield
    pipeline.stop()

app = FastAPI(title="FootballBroadcastRadar", version="0.1.0", lifespan=lifespan)
STATIC = Path(__file__).resolve().parents[1] / "overlay"
app.mount("/overlay", StaticFiles(directory=STATIC, html=True), name="overlay")

@app.get("/")
async def root():
    return {"name": "FootballBroadcastRadar", "status": "ready",
            "operator": "/overlay/", "obs_overlay": "/overlay/?view=obs", "websocket": "/ws"}

@app.get("/api/status")
async def status():
    return {**pipeline.status(), "hls_configured": bool(settings.hls_url)}

@app.post("/api/start")
async def start():
    if not settings.hls_url:
        return {"ok": False, "error": "Configura HLS_URL en .env y reinicia el servicio."}
    pipeline.start()
    return {"ok": True, "message": "Motor de captura iniciado."}

@app.post("/api/stop")
async def stop():
    pipeline.stop()
    return {"ok": True}

@app.websocket("/ws")
async def websocket_endpoint(ws: WebSocket):
    await ws.accept()
    clients.add(ws)
    await ws.send_json(latest)
    try:
        while True:
            msg = await ws.receive_text()
            try:
                data = json.loads(msg)
                if data.get("type") in {"operator_update", "manual_radar"}:
                    await broadcast(data)
            except json.JSONDecodeError:
                pass
    except WebSocketDisconnect:
        clients.discard(ws)
