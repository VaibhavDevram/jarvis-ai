import asyncio
import threading
from datetime import datetime
from typing import Any, Dict, List, Optional, Set

from backend.config import settings


class JarvisState:
    """Thread-safe state store with WebSocket broadcast support."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._status: str = "IDLE"  # IDLE, LISTENING, THINKING, SPEAKING, EXECUTING, ERROR
        self._last_response: str = "System online. Ready for your command."
        self._history: List[Dict[str, str]] = [
            {
                "role": "jarvis",
                "text": "Initializing Jarvis. Backend core online.",
                "time": datetime.now().strftime("%H:%M:%S"),
                "tag": "SYSTEM",
            }
        ]
        self._loop: Optional[asyncio.AbstractEventLoop] = None
        self._subscribers: Set[asyncio.Queue] = set()

    def bind_loop(self, loop: asyncio.AbstractEventLoop) -> None:
        self._loop = loop

    def subscribe(self) -> asyncio.Queue:
        q: asyncio.Queue = asyncio.Queue(maxsize=50)
        self._subscribers.add(q)
        return q

    def unsubscribe(self, q: asyncio.Queue) -> None:
        self._subscribers.discard(q)

    def _emit(self, event_type: str, payload: Dict[str, Any]) -> None:
        message = {
            "type": event_type,
            "timestamp": datetime.now().isoformat(timespec="seconds"),
            "data": payload,
        }
        loop = self._loop
        if loop and loop.is_running():
            loop.call_soon_threadsafe(self._fan_out, message)

    def _fan_out(self, message: Dict[str, Any]) -> None:
        dead: List[asyncio.Queue] = []
        for q in list(self._subscribers):
            try:
                if q.full():
                    q.get_nowait()
                q.put_nowait(message)
            except Exception:
                dead.append(q)
        for q in dead:
            self._subscribers.discard(q)

    def set_status(self, status: str) -> None:
        with self._lock:
            self._status = status
        self._emit("status", {"status": status})

    def add_entry(self, role: str, text: str, tag: str = "INFO") -> None:
        entry = {
            "role": role,
            "text": text,
            "time": datetime.now().strftime("%H:%M:%S"),
            "tag": tag,
        }
        with self._lock:
            self._history.append(entry)
            if len(self._history) > 60:
                self._history = self._history[-60:]
            if role == "jarvis":
                self._last_response = text
        self._emit("entry", entry)

    def snapshot(self) -> Dict[str, Any]:
        with self._lock:
            return {
                "status": self._status,
                "last_response": self._last_response,
                "history": list(self._history),
                "openai_configured": bool(settings.openai_api_key),
                "news_configured": bool(settings.news_api_key),
                "model": settings.openai_model,
            }


state = JarvisState()
