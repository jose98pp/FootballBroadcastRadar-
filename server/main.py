from __future__ import annotations

import asyncio
import json
import logging
import secrets
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.staticfiles import StaticFiles

from config.settings import get_settings
from engine.capture.web_source import SourceInspectionError, inspect_page
from engine.capture.browser_source import inspect_page_dynamic
from engine.pipeline import AnalysisPipeline

logging.basicConfig(level=logging.INFO)
log = logging.getLogger(__name__)
settings = get_settings()
clients: set[WebSocket] = set()
radar_state = {"players": [], "ball": None, "updated_at": None, "coordinate_space": "pitch_normalized"}
latest = {"type": "analysis_status", "running": False, "players": [], "ball": None,
          "confidence": 0, "message": "Motor detenido."}
loop = None
# In-memory only: source URLs may contain short-lived signed query parameters.
source_candidates: dict[str, dict] = {}
selected_source: dict | None = None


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
            players.append({"id": str(item.get("id", index))[:48], "x": round(x, 5),
                            "y": round(y, 5), "team": team,
                            "number": str(item.get("number", ""))[:3]})
        except (KeyError, TypeError, ValueError):
            continue
    ball = None
    raw_ball = data.get("ball")
    if isinstance(raw_ball, dict):
        try:
            ball = {"x": round(max(0.0, min(1.0, float(raw_ball["x"]))), 5),
                    "y": round(max(0.0, min(1.0, float(raw_ball["y"]))), 5)}
        except (KeyError, TypeError, ValueError):
            pass
    return {"players": players, "ball": ball,
            "updated_at": asyncio.get_running_loop().time(),
            "coordinate_space": "pitch_normalized"}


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


app = FastAPI(title="FootballBroadcastRadar", version="0.3.0", lifespan=lifespan)
STATIC = Path(__file__).resolve().parents[1] / "overlay"
app.mount("/overlay", StaticFiles(directory=STATIC, html=True), name="overlay")


@app.get("/")
async def root():
    return {"name": "FootballBroadcastRadar", "status": "ready",
            "operator": "/overlay/", "obs_overlay": "/overlay/?view=obs", "websocket": "/ws"}


@app.get("/api/status")
async def status():
    return {**pipeline.status(), "hls_configured": bool(settings.hls_url),
            "selected_source": bool(selected_source), "radar_state": radar_state}


@app.post("/api/sources/inspect")
async def inspect_source(payload: dict):
    global source_candidates, selected_source
    page_url = str(payload.get("url", "")).strip()
    try:
        result = await asyncio.to_thread(inspect_page, page_url)
    except SourceInspectionError as exc:
        return {"ok": False, "error": str(exc)}
    source_candidates = {}
    selected_source = None
    public_candidates = []
    for item in result["candidates"]:
        candidate_id = secrets.token_urlsafe(9)
        source_candidates[candidate_id] = item
        public_candidates.append({**item, "id": candidate_id})
    return {"ok": True, "page_url": result["page_url"], "candidates": public_candidates,
            "iframes": result["iframes"], "notes": result["notes"]}


@app.post("/api/sources/inspect-browser")
async def inspect_source_browser(payload: dict):
    """Inspect a public page in a temporary, isolated Chromium context."""
    global source_candidates, selected_source
    page_url = str(payload.get("url", "")).strip()
    try:
        result = await inspect_page_dynamic(page_url)
    except SourceInspectionError as exc:
        return {"ok": False, "error": str(exc)}
    except Exception:
        log.exception("Dynamic source inspection failed")
        return {"ok": False, "error": "No se pudo completar la inspección dinámica. Revisa la instalación de Chromium y los registros locales."}
    source_candidates = {}
    selected_source = None
    public_candidates = []
    for item in result["candidates"]:
        candidate_id = secrets.token_urlsafe(9)
        source_candidates[candidate_id] = item
        public_candidates.append({**item, "id": candidate_id})
    return {"ok": True, "page_url": result["page_url"], "candidates": public_candidates,
            "iframes": result["iframes"], "notes": result["notes"]}


@app.post("/api/sources/select")
async def select_source(payload: dict):
    global selected_source
    candidate_id = str(payload.get("candidate_id", ""))
    candidate = source_candidates.get(candidate_id)
    if not candidate:
        return {"ok": False, "error": "La fuente ya no está disponible. Analiza la página otra vez."}
    selected_source = dict(candidate)
    return {"ok": True, "kind": candidate["kind"], "url": candidate["url"],
            "message": "Fuente seleccionada. Puedes reproducirla o iniciar el análisis."}


@app.post("/api/start")
async def start():
    source_url = selected_source["url"] if selected_source else settings.hls_url
    if not source_url:
        return {"ok": False, "error": "Pega la URL de una página, selecciona una fuente compatible o configura HLS_URL en .env."}
    pipeline.start(source_url=source_url)
    if pipeline.error:
        return {"ok": False, "error": pipeline.error}
    return {"ok": True, "message": "Motor de análisis iniciado con la fuente seleccionada."}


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
            if isinstance(data, dict) and data.get("type") in {"operator_update", "manual_radar"}:
                radar_state.update(clean_radar_update(data))
                await broadcast_radar()
    except WebSocketDisconnect:
        clients.discard(ws)
