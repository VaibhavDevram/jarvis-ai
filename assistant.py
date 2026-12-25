import os
import re
import threading
import webbrowser
from typing import Dict, Any, List
from datetime import datetime
from urllib.parse import quote_plus

import requests
import pyttsx3
from gtts import gTTS
import pygame
from openai import OpenAI

import musicLibrary

NEWS_API_KEY = os.getenv("NEWS_API_KEY", "")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")

_tts_lock = threading.Lock()
_engine = None
try:
    _engine = pyttsx3.init()
except Exception:
    _engine = None


class JarvisState:
    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.status: str = "STANDBY"  # STANDBY, LISTENING, THINKING, SPEAKING
        self.last_response: str = "System online. Ready for your command."
        self.history: List[Dict[str, str]] = [
            {
                "role": "jarvis",
                "text": "Initializing Jarvis.... All subsystems online.",
                "time": datetime.now().strftime("%H:%M:%S"),
                "tag": "SYSTEM",
            }
        ]

    def set_status(self, status: str) -> None:
        with self.lock:
            self.status = status

    def add_entry(self, role: str, text: str, tag: str = "INFO") -> None:
        with self.lock:
            self.history.append(
                {
                    "role": role,
                    "text": text,
                    "time": datetime.now().strftime("%H:%M:%S"),
                    "tag": tag,
                }
            )
            if len(self.history) > 40:
                self.history = self.history[-40:]
            if role == "jarvis":
                self.last_response = text

    def snapshot(self) -> Dict[str, Any]:
        with self.lock:
            return {
                "status": self.status,
                "last_response": self.last_response,
                "history": list(self.history),
                "openai_configured": bool(OPENAI_API_KEY),
                "news_configured": bool(NEWS_API_KEY),
            }


state = JarvisState()


def speak_local(text: str) -> None:
    """Fallback local TTS using pyttsx3."""
    if _engine is None:
        return
    try:
        _engine.say(text)
        _engine.runAndWait()
    except Exception:
        pass


def speak(text: str, async_mode: bool = True) -> None:
    """Convert text to speech using gTTS + pygame-ce with pyttsx3 fallback."""
    print(f"Jarvis: {text}")

    def _run() -> None:
        with _tts_lock:
            state.set_status("SPEAKING")
            temp_file = "temp_jarvis.mp3"
            try:
                tts = gTTS(text)
                tts.save(temp_file)

                if not pygame.mixer.get_init():
                    pygame.mixer.init()
                pygame.mixer.music.load(temp_file)
                pygame.mixer.music.play()

                while pygame.mixer.music.get_busy():
                    pygame.time.Clock().tick(15)

                pygame.mixer.music.unload()
            except Exception as exc:
                print(f"[TTS fallback to pyttsx3]: {exc}")
                speak_local(text)
            finally:
                if os.path.exists(temp_file):
                    try:
                        os.remove(temp_file)
                    except OSError:
                        pass
                state.set_status("STANDBY")

    if async_mode:
        threading.Thread(target=_run, daemon=True).start()
    else:
        _run()


def ai_process(command: str) -> str:
    """Send complex queries to OpenAI's GPT model."""
    if not OPENAI_API_KEY:
        return (
            "OpenAI API key is not set yet. Add OPENAI_API_KEY to your environment "
            "to unlock live GPT-4o-mini reasoning."
        )
    client = OpenAI(api_key=OPENAI_API_KEY)
    completion = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[
            {
                "role": "system",
                "content": (
                    "You are J.A.R.V.I.S., a sharp, witty, ultra-capable AI assistant "
                    "inspired by Iron Man. Keep answers concise (1-3 sentences) and "
                    "optimized for voice readout."
                ),
            },
            {"role": "user", "content": command},
        ],
    )
    return completion.choices[0].message.content or "I processed that, sir."


def fetch_news() -> str:
    """Fetch top headlines from NewsAPI."""
    if not NEWS_API_KEY:
        return (
            "NewsAPI key is not configured. Set NEWS_API_KEY in your environment "
            "to stream live headlines."
        )
    r = requests.get(
        f"https://newsapi.org/v2/top-headlines?country=in&apiKey={NEWS_API_KEY}",
        timeout=10,
    )
    if r.status_code != 200:
        return "I couldn't reach the news feed right now."
    articles = r.json().get("articles", [])[:4]
    if not articles:
        return "No breaking headlines found at the moment."
    headlines = [a["title"] for a in articles if a.get("title")]
    return "Top headlines: " + " | ".join(headlines)


SITE_MAP = {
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


def _execute_single(cmd: str) -> tuple[str, str]:
    """Execute one atomic command and return (reply, tag)."""
    low = cmd.lower().strip()
    if any(w in low for w in ("exit", "quit", "stop jarvis", "goodbye", "stop listening")):
        return "Goodbye! Standing by whenever you need me.", "SYSTEM"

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
        link = musicLibrary.music.get(song)
        if link:
            webbrowser.open(link)
            return f"Playing {song.title()} from your music library.", "MEDIA"
        # Dynamic YouTube search fallback so ANY song or video works
        webbrowser.open(f"https://www.youtube.com/results?search_query={quote_plus(song)}")
        return f"Searching YouTube to play {song}.", "MEDIA"

    if "news" in low:
        return fetch_news(), "NEWS"
    if "time" in low:
        return f"It is currently {datetime.now().strftime('%I:%M %p')}.", "INFO"
    if "date" in low:
        return f"Today is {datetime.now().strftime('%A, %B %d, %Y')}.", "INFO"
    if low in ("jarvis", "hey jarvis", "wake up"):
        return "Ya. Online and ready, sir.", "WAKE"

    return ai_process(cmd), "AI"


def process_command(raw_command: str, source: str = "VOICE") -> Dict[str, Any]:
    """Route single or chained multi-step commands and respond."""
    cmd = raw_command.strip()
    if not cmd:
        return state.snapshot()

    state.add_entry("user", cmd, source)
    state.set_status("THINKING")

    # Split chained commands like "open youtube and then play skyfall"
    parts = [p.strip() for p in re.split(r"\b(?:and then|then|and)\b|,", cmd, flags=re.IGNORECASE) if p.strip()]
    if not parts:
        parts = [cmd]

    replies: List[str] = []
    last_tag = "ACTION"
    for part in parts:
        reply, tag = _execute_single(part)
        replies.append(reply)
        last_tag = tag

    combined_reply = " ".join(replies)
    state.add_entry("jarvis", combined_reply, last_tag)
    speak(combined_reply, async_mode=True)
    return {"reply": combined_reply, "tag": last_tag, "state": state.snapshot()}
