import asyncio
from contextlib import asynccontextmanager
from typing import Any, Dict

from fastapi import Depends, FastAPI, WebSocket, WebSocketDisconnect
from pydantic import BaseModel, Field

from backend.assistant import process_command
from backend.config import logger
from backend.memory import memory
from backend.security import verify_http_request, verify_websocket
from backend.state import state
from backend.tools.registry import get_system_telemetry
from backend.voice import OfflineWakeSTT, voice_engine
from backend.wow import morning_briefing, run_routine, screen_status

mic_listener = OfflineWakeSTT(
    on_command=lambda text: process_command(text, source="MIC", speak_reply=True),
    voice_engine=voice_engine,
)


class CommandRequest(BaseModel):
    command: str = Field(..., min_length=1, max_length=1000)
    source: str = Field(default="API", max_length=32)
    speak: bool = Field(default=True)


@asynccontextmanager
async def lifespan(app: FastAPI):
    state.bind_loop(asyncio.get_running_loop())
    logger.info("Jarvis FastAPI backend initialized (WebSockets ready).")
    yield
    logger.info("Jarvis FastAPI backend shutting down.")


app = FastAPI(title="J.A.R.V.I.S. Backend", version="1.0.0", lifespan=lifespan)


@app.get("/api/health")
async def health() -> Dict[str, str]:
    """Public liveness check (contains no sensitive data)."""
    return {"status": "ok"}


@app.get("/api/status", dependencies=[Depends(verify_http_request)])
async def get_status() -> Dict[str, Any]:
    """Return current assistant state (requires session token + allowed Origin)."""
    return state.snapshot()


@app.post("/api/command", dependencies=[Depends(verify_http_request)])
async def post_command(req: CommandRequest) -> Dict[str, Any]:
    """Execute an allow-listed command (requires session token + allowed Origin)."""
    return process_command(req.command, source=req.source, speak_reply=req.speak)


@app.post("/api/voice/stop", dependencies=[Depends(verify_http_request)])
async def stop_voice() -> Dict[str, str]:
    """Interrupt Jarvis speech immediately (barge-in)."""
    voice_engine.interrupt()
    return {"status": "stopped"}


@app.post("/api/mic/start", dependencies=[Depends(verify_http_request)])
async def start_mic() -> Dict[str, Any]:
    """Start live offline microphone listening (sounddevice + faster-whisper)."""
    return mic_listener.start()


@app.post("/api/mic/stop", dependencies=[Depends(verify_http_request)])
async def stop_mic() -> Dict[str, Any]:
    """Stop live microphone listening."""
    return mic_listener.stop()


@app.get("/api/telemetry", dependencies=[Depends(verify_http_request)])
async def telemetry() -> Dict[str, Any]:
    """Live CPU, RAM, and battery telemetry."""
    return get_system_telemetry()


@app.get("/api/memory", dependencies=[Depends(verify_http_request)])
async def get_memory() -> Dict[str, Any]:
    """Return saved facts, notes, and recent history."""
    return {
        "facts": memory.list_facts(),
        "notes": memory.list_notes(),
        "history": memory.recent_history(),
    }


@app.get("/api/briefing", dependencies=[Depends(verify_http_request)])
async def briefing(city: str = "") -> Dict[str, Any]:
    """Generate and speak the morning briefing."""
    return morning_briefing(city=city)


@app.post("/api/routine/{name}", dependencies=[Depends(verify_http_request)])
async def trigger_routine(name: str) -> Dict[str, Any]:
    """Run a saved routine ('work' or 'presentation') and emit live task-chain events."""
    return run_routine(name)


@app.get("/api/screen/status", dependencies=[Depends(verify_http_request)])
async def get_screen_status() -> Dict[str, Any]:
    """Check readiness for on-demand screen vision debugging."""
    return screen_status()


@app.websocket("/ws")
async def websocket_endpoint(ws: WebSocket) -> None:
    """Real-time bidirectional WebSocket channel (no polling)."""
    if not verify_websocket(ws):
        await ws.close(code=1008, reason="Unauthorized")
        return

    await ws.accept()
    queue = state.subscribe()
    try:
        # Push initial snapshot immediately upon connect
        await ws.send_json({"type": "snapshot", "data": state.snapshot()})

        async def _sender() -> None:
            while True:
                msg = await queue.get()
                await ws.send_json(msg)

        async def _receiver() -> None:
            while True:
                payload = await ws.receive_json()
                cmd = str(payload.get("command", "")).strip()
                source = str(payload.get("source", "WS"))[:32]
                speak_reply = bool(payload.get("speak", True))
                if cmd:
                    await asyncio.to_thread(process_command, cmd, source, speak_reply)

        sender_task = asyncio.create_task(_sender())
        receiver_task = asyncio.create_task(_receiver())
        done, pending = await asyncio.wait(
            {sender_task, receiver_task}, return_when=asyncio.FIRST_COMPLETED
        )
        for task in pending:
            task.cancel()
        for task in done:
            _ = task.exception()
    except WebSocketDisconnect:
        logger.info("WebSocket client disconnected.")
    finally:
        state.unsubscribe(queue)
