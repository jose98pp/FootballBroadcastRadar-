from __future__ import annotations

import asyncio
import json
import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.staticfiles import StaticFiles

from config.settings import get_settings
from engine.pipeline import AnalysisPipeline

logging.basicConfig(level=logging.INFO)
settings = get_settings()
clients: set[WebSocket] = set()
radar_state = {
    "players": [],
    "ball": None,
    "updated_at": None,
    "coordinate_space": "pitch_normalized",
}
latest = {
    "type": "analysis_status",
    "running": False,
    "players": [],
    "ball": None,
    "confidence": 0,
    "message": "Motor detenido.",
}
loop = None


async def broadcast(payload: dict):
    global latest
    message = dict(payload)
    if message.get("type") == "analysis_status":
        message["radar_state"] = radar_state.copy()
    latest = message
    stale = []
    for ws in list(clients):
        try:
            await ws.send_json(message)
        except Exception:
            stale.append(ws)
    for ws in stale:
        clients.discard(ws)


def publish_from_thread(payload: dict):
    if loop and not loop.is_closed():
        asyncio.run_coroutine_threadsafe(broadcast(payload), loop)


def clean_radar_update(data: dict) -> dict:
    """Validate and clamp operator coordinates before relaying them."""
    players = []
    raw_players = data.get("players", [])
    if not isinstance(raw_players, list):
        raw_players = []
    for index, item in enumerate(raw_players[:36]):
        if not isinstance(item, dict):
            continue
        try:
            x = max(0.0, min(1.0, float(item["x"])))
            y = max(0.0, min(1.0, float(item["y"])))
            team = "away" if item.get("team") == "away" else "home"
            players.append({
                "id": str(item.get("id", index))[:48],
                "x": round(x, 5),
                "y": round(y, 5),
                "team": team,
                "number": str(item.get("number", ""))[:3],
            })
        except (KeyError, TypeError, ValueError):
            continue

    ball = None
    raw_ball = data.get("ball")
    if isinstance(raw_ball, dict):
        try:
            ball = {
                "x": round(max(0.0, min(1.0, float(raw_ball["x"]))), 5),
                "y": round(max(0.0, min(1.0, float(raw_ball["y"]))), 5),
            }
        except (KeyError, TypeError, ValueError):
            ball = None

    return {
        "players": players,
        "ball": ball,
        "updated_at": asyncio.get_running_loop().time(),
        "coordinate_space": "pitch_normalized",
    }


async def broadcast_radar():
    global latest
    message = {"type": "radar_state", "radar_state": radar_state.copy()}
    latest = {**latest, **message}
    stale = []
    for ws in list(clients):
        try:
            await ws.send_json(message)
        except Exception:
            stale.append(ws)
    for ws in stale:
        clients.discard(ws)


pipeline = AnalysisPipeline(settings, publish_from_thread)


@asynccontextmanager
async def lifespan(app: FastAPI):
    global loop
    loop = asyncio.get_running_loop()
    yield
    pipeline.stop()


app = FastAPI(title="FootballBroadcastRadar", version="0.2.0", lifespan=lifespan)
STATIC = Path(__file__).resolve().parents[1] / "overlay"
app.mount("/overlay", StaticFiles(directory=STATIC, html=True), name="overlay")


@app.get("/")
async def root():
    return {
        "name": "FootballBroadcastRadar",
        "status": "ready",
        "operator": "/overlay/",
        "obs_overlay": "/overlay/?view=obs",
        "websocket": "/ws",
    }


@app.get("/api/status")
async def status():
    return {
        **pipeline.status(),
        "hls_configured": bool(settings.hls_url),
        "radar_state": radar_state,
    }


@app.post("/api/start")
async def start():
    if not settings.hls_url:
        return {
            "ok": False,
            "error": "Configura HLS_URL en .env y reinicia el servicio.",
        }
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
    await ws.send_json({**latest, "radar_state": radar_state.copy()})
    try:
        while True:
            raw = await ws.receive_text()
            try:
                data = json.loads(raw)
            except json.JSONDecodeError:
                continue

            if data.get("type") in {"operator_update", "manual_radar"}:
                radar_state.update(clean_radar_update(data))
                await broadcast_radar()
    except WebSocketDisconnect:
        clients.discard(ws)
