import webbrowser
from typing import Any, Dict, List

from backend.config import settings
from backend.memory import memory
from backend.state import state
from backend.tools.registry import get_system_telemetry, get_weather
from backend.voice import voice_engine

ROUTINES: Dict[str, List[Dict[str, str]]] = {
    "work": [
        {"step": "Opening GitHub", "url": "https://github.com"},
        {"step": "Opening ChatGPT", "url": "https://chatgpt.com"},
        {"step": "Opening Gmail", "url": "https://mail.google.com"},
    ],
    "presentation": [
        {"step": "Opening Google Slides", "url": "https://slides.new"},
        {"step": "Muting voice output for presentation", "action": "mute"},
    ],
}


def morning_briefing(city: str = "") -> Dict[str, Any]:
    """Generate a concise morning briefing from weather, telemetry, and saved notes."""
    weather = get_weather(city)
    telemetry = get_system_telemetry()
    notes = memory.list_notes(limit=3)

    parts = [f"Weather: {weather}."]
    if telemetry.get("battery_percent") is not None:
        parts.append(
            f"Battery is at {telemetry['battery_percent']} percent"
            + (" and charging." if telemetry.get("charging") else ".")
        )
    if telemetry.get("cpu_percent") is not None:
        parts.append(
            f"CPU at {telemetry['cpu_percent']} percent, RAM at {telemetry['ram_percent']} percent."
        )
    if notes:
        parts.append("Top notes: " + "; ".join(n["text"] for n in notes) + ".")
    else:
        parts.append("You have no pending notes.")

    summary = " ".join(parts)
    state.add_entry("jarvis", summary, "BRIEFING")
    voice_engine.speak(summary, async_mode=True)
    return {"summary": summary, "weather": weather, "telemetry": telemetry, "notes": notes}


def run_routine(name: str) -> Dict[str, Any]:
    """Execute a saved multi-step routine and broadcast each step over WebSockets."""
    key = name.lower().replace("mode", "").strip()
    steps = ROUTINES.get(key)
    if not steps:
        available = ", ".join(ROUTINES.keys())
        msg = f"Unknown routine '{name}'. Available routines: {available}."
        return {"ok": False, "message": msg, "steps": []}

    state.set_status("EXECUTING")
    executed: List[str] = []
    for item in steps:
        label = item["step"]
        state.add_entry("jarvis", f"Task chain: {label}", "ROUTINE")
        if "url" in item:
            webbrowser.open(item["url"])
        elif item.get("action") == "mute":
            voice_engine.interrupt()
        executed.append(label)

    state.set_status("IDLE")
    return {"ok": True, "routine": key, "steps": executed}


def screen_status() -> Dict[str, Any]:
    """Readiness check for 'What's on my screen?' vision debugging."""
    return {
        "vision_ready": bool(settings.openai_api_key),
        "model": settings.openai_model,
        "privacy": "Screenshot is captured only when explicitly requested.",
    }
