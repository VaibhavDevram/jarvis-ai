import threading
import webbrowser
from datetime import datetime
from typing import Any, Callable, Dict
from urllib.parse import quote_plus

import requests

from backend import music_library
from backend.config import logger
from backend.memory import memory
from backend.voice import voice_engine


def get_system_telemetry() -> Dict[str, Any]:
    """Return live CPU, RAM, and battery telemetry."""
    try:
        import psutil

        battery = psutil.sensors_battery()
        return {
            "cpu_percent": psutil.cpu_percent(interval=0.1),
            "ram_percent": psutil.virtual_memory().percent,
            "battery_percent": round(battery.percent, 1) if battery else None,
            "charging": bool(battery.power_plugged) if battery else None,
        }
    except ImportError:
        return {"error": "psutil not installed", "cpu_percent": None, "ram_percent": None}


def get_weather(city: str = "") -> str:
    """Fetch concise current weather from wttr.in (no API key required)."""
    try:
        url = f"https://wttr.in/{quote_plus(city)}?format=3" if city else "https://wttr.in/?format=3"
        r = requests.get(url, timeout=6)
        if r.status_code == 200 and r.text.strip():
            return r.text.strip()
    except Exception as exc:
        logger.warning("Weather lookup failed: %s", exc)
    return "Could not fetch weather right now."


def set_timer(seconds: int, label: str = "Timer") -> str:
    """Schedule a non-blocking countdown timer that alerts via voice."""
    safe_seconds = max(1, min(int(seconds), 86400))

    def _done() -> None:
        voice_engine.speak(f"Timer finished: {label}.", async_mode=True)

    timer = threading.Timer(safe_seconds, _done)
    timer.daemon = True
    timer.start()
    return f"Timer set for {safe_seconds} seconds ({label})."


def play_youtube(query: str) -> str:
    """Play a known track directly, or open YouTube search for any query."""
    key = query.lower().strip()
    link = music_library.music.get(key)
    if link:
        webbrowser.open(link)
        return f"Playing {query}."
    webbrowser.open(f"https://www.youtube.com/results?search_query={quote_plus(query)}")
    return f"Opening YouTube for {query}."


def remember_fact(key: str, value: str) -> str:
    memory.set_fact(key, value)
    return f"I'll remember that {key} is {value}."


def recall_fact(key: str) -> str:
    val = memory.get_fact(key)
    return f"Your {key} is {val}." if val else f"I don't have anything saved for {key}."


def add_note(text: str) -> str:
    note_id = memory.add_note(text)
    return f"Saved note #{note_id}: {text}"


# Explicit allow-list of callable tools (never raw shell commands)
TOOLS: Dict[str, Callable[..., Any]] = {
    "get_system_telemetry": get_system_telemetry,
    "get_weather": get_weather,
    "set_timer": set_timer,
    "play_youtube": play_youtube,
    "remember_fact": remember_fact,
    "recall_fact": recall_fact,
    "add_note": add_note,
}
