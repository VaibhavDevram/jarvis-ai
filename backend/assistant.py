import os
import re
import threading
import webbrowser
from datetime import datetime
from typing import Any, Dict, List, Tuple
from urllib.parse import quote_plus

import pygame
import pyttsx3
import requests
from gtts import gTTS
from openai import OpenAI

from backend import music_library
from backend.config import logger, settings
from backend.state import state
from backend.voice import voice_engine

_tts_lock = threading.Lock()
_engine = None
try:
    _engine = pyttsx3.init()
except Exception:
    _engine = None

# Explicit allow-list of safe sites (never runs raw shell commands)
SITE_MAP: Dict[str, str] = {
    "google": "https://google.com",
    "youtube": "https://youtube.com",
    "yt": "https://youtube.com",
    "facebook": "https://facebook.com",
    "linkedin": "https://linkedin.com",
    "github": "https://github.com",
    "instagram": "https://instagram.com",
    "insta": "https://instagram.com",
    "gmail": "https://mail.google.com",
    "spotify": "https://open.spotify.com",
    "chatgpt": "https://chatgpt.com",
    "whatsapp": "https://web.whatsapp.com",
}


def speak_local(text: str) -> None:
    if _engine is None:
        return
    try:
        _engine.say(text)
        _engine.runAndWait()
    except Exception as exc:
        logger.warning("pyttsx3 fallback failed: %s", exc)


def speak(text: str, async_mode: bool = True) -> None:
    logger.info("Jarvis says: %s", text)
    voice_engine.speak(text, async_mode=async_mode)


# Common Whisper mishearings for "Jarvis"
WAKE_WORD_PATTERN = re.compile(
    r"\b(?:hey\s+|ok\s+|okay\s+)?(?:jarvis|jarvo|jarvish|jarves|jervis|jarviss|jarv|jarvies|javis)\b",
    re.IGNORECASE,
)


def _offline_reply(command: str) -> str:
    low = command.lower()
    if any(w in low for w in ("who are you", "your name", "introduce")):
        return "I am Jarvis, your desktop AI assistant."
    if any(w in low for w in ("how are you", "how r u")):
        return "All systems are nominal and ready, sir."
    if any(w in low for w in ("thank", "thanks")):
        return "Always a pleasure, sir."
    if any(w in low for w in ("what can you do", "help")):
        return "I can open websites, play music on YouTube, tell the time and date, fetch news, and answer questions."
    if "joke" in low:
        return "Why do programmers prefer dark mode? Because light attracts bugs."
    return (
        "Add your OPENAI_API_KEY to .env for full AI answers. "
        "For now I can open websites, play YouTube tracks, tell time and date, and handle basic chat."
    )


def ai_process(command: str) -> str:
    if not settings.openai_api_key:
        return _offline_reply(command)
    client = OpenAI(
        api_key=settings.openai_api_key,
        base_url=settings.openai_base_url or None,
    )
    completion = client.chat.completions.create(
        model=settings.openai_model,
        messages=[
            {
                "role": "system",
                "content": (
                    "You are J.A.R.V.I.S., a concise, capable desktop AI assistant. "
                    "Keep replies short (1-3 sentences) and suitable for voice."
                ),
            },
            {"role": "user", "content": command},
        ],
    )
    return completion.choices[0].message.content or "Done."


def fetch_news() -> str:
    if not settings.news_api_key:
        return "NewsAPI key is not configured. Set NEWS_API_KEY in .env for live headlines."
    r = requests.get(
        f"https://newsapi.org/v2/top-headlines?country=in&apiKey={settings.news_api_key}",
        timeout=10,
    )
    if r.status_code != 200:
        return "Could not fetch news headlines right now."
    articles = r.json().get("articles", [])[:4]
    if not articles:
        return "No breaking headlines found."
    titles = [a["title"] for a in articles if a.get("title")]
    return "Top headlines: " + " | ".join(titles)


def _execute_single(cmd: str) -> Tuple[str, str]:
    low = cmd.lower().strip()
    if any(w in low for w in ("exit", "quit", "stop jarvis", "goodbye", "stop listening")):
        return "Goodbye. Standing by.", "SYSTEM"

    if low.startswith("open "):
        target = low.replace("open ", "", 1).strip()
        for key, url in SITE_MAP.items():
            if key in target:
                webbrowser.open(url)
                return f"Opening {key.title()}.", "ACTION"
        webbrowser.open(f"https://www.google.com/search?q={quote_plus(target)}")
        return f"Searching for {target}.", "ACTION"

    if low.startswith(("search ", "google ")):
        query = re.sub(r"^(search|google)\s+(for\s+)?", "", low).strip()
        webbrowser.open(f"https://www.google.com/search?q={quote_plus(query)}")
        return f"Searching Google for {query}.", "ACTION"

    if low.startswith("play "):
        song = low.replace("play ", "", 1).strip()
        link = music_library.music.get(song)
        if link:
            webbrowser.open(link)
            return f"Playing {song.title()}.", "MEDIA"
        webbrowser.open(f"https://www.youtube.com/results?search_query={quote_plus(song)}")
        return f"Searching YouTube for {song}.", "MEDIA"

    if "news" in low:
        return fetch_news(), "NEWS"
    if "time" in low:
        return f"It is currently {datetime.now().strftime('%I:%M %p')}.", "INFO"
    if "date" in low:
        return f"Today is {datetime.now().strftime('%A, %B %d, %Y')}.", "INFO"
    if low in ("jarvis", "hey jarvis", "wake up"):
        return "Ya. Online and ready.", "WAKE"

    return ai_process(cmd), "AI"


def process_command(raw_command: str, source: str = "API", speak_reply: bool = True) -> Dict[str, Any]:
    cmd = raw_command.strip()
    if not cmd:
        return {"reply": "", "tag": "EMPTY", "state": state.snapshot()}

    low = cmd.lower()
    state.add_entry("user", cmd, source)
    # Fuzzy wake word match ("jarvis", "jarvo", "jarvish", "jervis", etc.)
    has_wake = bool(WAKE_WORD_PATTERN.search(low))
    if not has_wake:
        # In voice/mic mode, silently ignore background speech without "Jarvis"
        if source == "MIC":
            state.set_status("LISTENING")
            return {"reply": "", "tag": "IGNORED", "state": state.snapshot()}
        reply = "Say 'Jarvis' before your command (for example: 'Jarvis open YouTube')."
        state.add_entry("jarvis", reply, "WAKE")
        if speak_reply:
            speak(reply, async_mode=True)
        return {
            "reply": reply,
            "tag": "IGNORED",
            "state": state.snapshot(),
        }

    cleaned = WAKE_WORD_PATTERN.sub("", cmd, count=1).lstrip(" ,:-").strip()
    if not cleaned:
        reply = "Yes sir."
        state.add_entry("jarvis", reply, "WAKE")
        if speak_reply:
            speak(reply, async_mode=True)
        return {"reply": reply, "tag": "WAKE", "state": state.snapshot()}

    state.set_status("THINKING")

    parts = [
        p.strip()
        for p in re.split(r"\b(?:and then|then|and)\b|,", cleaned, flags=re.IGNORECASE)
        if p.strip()
    ] or [cleaned]

    replies: List[str] = ["Yes sir."]
    last_tag = "ACTION"
    state.set_status("EXECUTING")
    for part in parts:
        try:
            reply, tag = _execute_single(part)
            replies.append(reply)
            last_tag = tag
        except Exception as exc:
            logger.exception("Error executing command '%s': %s", part, exc)
            state.set_status("ERROR")
            replies.append(f"Something went wrong while running '{part}'.")
            last_tag = "ERROR"

    combined = " ".join(replies)
    state.add_entry("jarvis", combined, last_tag)
    if speak_reply:
        speak(combined, async_mode=True)
    else:
        state.set_status("IDLE")

    return {"reply": combined, "tag": last_tag, "state": state.snapshot()}
