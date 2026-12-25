# J.A.R.V.I.S. // Neural Desktop AI Assistant

A modular, security-hardened **Windows Desktop AI Assistant** with a **FastAPI + WebSocket** backend and a **frameless transparent Electron + Three.js** overlay.

---

## Architecture

```mermaid
flowchart LR
    UI["Electron + Three.js Overlay\n(Transparent, Click-Through, Ctrl+Shift+J)"]
    WS["WebSocket /ws?token=...\n(Real-Time Push, No Polling)"]
    API["FastAPI Backend\n(127.0.0.1:8765, Token + Origin Guard)"]
    Brain["Assistant & Allow-Listed Tools\n(Intent Router, Multi-Step Chains)"]
    Voice["Voice Engine\n(edge-tts en-GB-RyanNeural + pyttsx3)"]
    Mem["SQLite Memory\n(Facts, Notes, History)"]
    Wow["Wow Features\n(Briefing, Work/Presentation Routines)"]

    UI <--> WS
    UI <--> API
    WS <--> Brain
    API <--> Brain
    Brain --> Voice
    Brain --> Mem
    Brain --> Wow
```

---

## Project Structure

```text
Jarvis AI/
├── main.py                      # Starts FastAPI/Uvicorn backend + CLI loop
├── backend/
│   ├── config.py                # .env loader, typed Settings, logging
│   ├── security.py              # Per-session random token & Origin check
│   ├── state.py                 # Thread-safe state + WebSocket broadcaster
│   ├── server.py                # FastAPI HTTP & WebSocket endpoints
│   ├── assistant.py             # Multi-step command router & OpenAI integration
│   ├── voice.py                 # edge-tts British voice + pyttsx3 + barge-in
│   ├── memory.py                # SQLite store (facts, notes, history)
│   ├── music_library.py         # Direct YouTube track mappings
│   ├── wow.py                   # Morning briefing, routines, screen status
│   └── tools/
│       └── registry.py          # Allow-listed safe tool registry
├── frontend/
│   ├── package.json             # Electron + Three.js
│   ├── main.js                  # Transparent always-on-top window + hotkey
│   ├── preload.js               # Secure contextBridge
│   └── src/                     # index.html, styles.css, orb.js, app.js
├── scripts/
│   └── install_autostart.ps1    # Optional Windows login autostart shortcut
├── tests/
│   └── test_phase1.py           # Automated security, HTTP & WebSocket tests
├── .env.example                 # Environment variable template
├── .gitignore                   # Protects .env, DBs, logs, caches
├── requirements.txt             # Python dependencies
└── DEMO_SCRIPT.md               # 60-second reel & recruiter demo script
```

---

## Security Design
- **Loopback only:** Binds strictly to `127.0.0.1`.
- **Session authentication:** Generates a fresh random token (`secrets.token_urlsafe(32)`) on every startup, required on all protected HTTP and WebSocket endpoints.
- **Origin enforcement:** Rejects unexpected browser `Origin` headers with `403 Forbidden`.
- **No raw shell execution:** All actions go through an explicit allow-list (`backend/tools/registry.py`).

---

## Setup & Run

```powershell
# 1. Install backend dependencies
pip install -r requirements.txt

# 2. Configure keys (optional for local commands)
copy .env.example .env

# 3. Run automated tests
python -m pytest -v

# 4. Start the backend
python main.py

# 5. Launch the Electron overlay (in a second terminal)
cd frontend
npm install
npm start
```

Press **`Ctrl+Shift+J`** anytime to show or hide the overlay.

### Optional Windows Autostart
```powershell
powershell -ExecutionPolicy Bypass -File scripts\install_autostart.ps1
```

### Python Version Note
Tested on **Python 3.14.7** (FastAPI, WebSockets, `edge-tts`, `pygame-ce`, `pyttsx3`, `psutil`, SQLite, `pytest`). For optional offline `openWakeWord`, `faster-whisper`, and `MediaPipe` hand gestures, use a **Python 3.12** virtual environment.
