import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

from assistant import process_command, state

HUD_HTML = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>J.A.R.V.I.S. // Neural HUD</title>
<style>
  :root {
    --bg: #030712;
    --panel: rgba(8, 20, 42, 0.72);
    --border: rgba(56, 189, 248, 0.28);
    --cyan: #38bdf8;
    --cyan-glow: rgba(56, 189, 248, 0.45);
    --amber: #f59e0b;
    --green: #10b981;
    --text: #e2e8f0;
    --muted: #94a3b8;
  }
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body {
    background: radial-gradient(circle at 50% 25%, #0b1f3a 0%, #030712 65%);
    color: var(--text);
    font-family: 'Segoe UI', system-ui, -apple-system, sans-serif;
    min-height: 100vh;
    overflow-x: hidden;
    display: flex;
    flex-direction: column;
  }
  .grid-bg {
    position: fixed; inset: 0; pointer-events: none; z-index: 0;
    background-image:
      linear-gradient(rgba(56,189,248,0.04) 1px, transparent 1px),
      linear-gradient(90deg, rgba(56,189,248,0.04) 1px, transparent 1px);
    background-size: 44px 44px;
  }
  header {
    position: relative; z-index: 2;
    display: flex; justify-content: space-between; align-items: center;
    padding: 16px 28px;
    border-bottom: 1px solid var(--border);
    background: rgba(3, 7, 18, 0.65);
    backdrop-filter: blur(10px);
  }
  .brand { display: flex; align-items: center; gap: 12px; letter-spacing: 0.22em; font-weight: 700; font-size: 1.05rem; color: var(--cyan); text-shadow: 0 0 14px var(--cyan-glow); }
  .dot { width: 10px; height: 10px; border-radius: 50%; background: var(--cyan); box-shadow: 0 0 12px var(--cyan); animation: blink 1.8s infinite; }
  @keyframes blink { 0%,100%{opacity:1} 50%{opacity:0.35} }
  .telemetry { display: flex; gap: 18px; font-size: 0.78rem; color: var(--muted); letter-spacing: 0.08em; }
  .telemetry span strong { color: var(--text); }
  main {
    position: relative; z-index: 2;
    flex: 1;
    display: grid;
    grid-template-columns: 1.1fr 0.9fr;
    gap: 24px;
    max-width: 1280px;
    width: 100%;
    margin: 0 auto;
    padding: 24px;
  }
  @media (max-width: 900px) { main { grid-template-columns: 1fr; } }
  .panel {
    background: var(--panel);
    border: 1px solid var(--border);
    border-radius: 18px;
    padding: 22px;
    backdrop-filter: blur(14px);
    box-shadow: 0 0 40px rgba(0, 0, 0, 0.45), inset 0 0 24px rgba(56, 189, 248, 0.05);
  }
  .core-panel {
    display: flex; flex-direction: column; align-items: center; justify-content: space-between;
    gap: 18px;
  }
  .canvas-wrap { position: relative; width: 320px; height: 320px; display: grid; place-items: center; }
  canvas { width: 320px; height: 320px; }
  .core-label {
    position: absolute; text-align: center; pointer-events: none;
  }
  .core-status {
    font-size: 0.85rem; letter-spacing: 0.25em; font-weight: 700; color: var(--cyan);
    text-shadow: 0 0 12px var(--cyan-glow);
  }
  .core-sub { font-size: 0.7rem; color: var(--muted); margin-top: 4px; letter-spacing: 0.14em; }
  .reply-box {
    width: 100%; text-align: center; font-size: 1rem; color: #f8fafc;
    min-height: 48px; padding: 12px 16px;
    border-radius: 12px;
    background: rgba(56, 189, 248, 0.07);
    border: 1px solid rgba(56, 189, 248, 0.18);
  }
  .controls { display: flex; width: 100%; gap: 10px; }
  input[type="text"] {
    flex: 1; background: rgba(2, 6, 23, 0.8); color: #fff;
    border: 1px solid var(--border); border-radius: 12px;
    padding: 13px 16px; font-size: 0.95rem; outline: none;
  }
  input[type="text"]:focus { border-color: var(--cyan); box-shadow: 0 0 16px rgba(56,189,248,0.28); }
  button {
    cursor: pointer; border: 1px solid var(--cyan); border-radius: 12px;
    background: rgba(56, 189, 248, 0.14); color: var(--cyan);
    font-weight: 600; padding: 0 18px; letter-spacing: 0.06em;
    transition: 0.2s;
  }
  button:hover { background: var(--cyan); color: #030712; box-shadow: 0 0 20px var(--cyan-glow); }
  .mic-btn.active { background: var(--green); border-color: var(--green); color: #030712; box-shadow: 0 0 24px rgba(16,185,129,0.65); }
  .chips { display: flex; flex-wrap: wrap; gap: 8px; justify-content: center; width: 100%; }
  .chip {
    font-size: 0.78rem; padding: 7px 13px; border-radius: 999px;
    border: 1px solid rgba(56,189,248,0.25); background: rgba(56,189,248,0.06); color: #cbd5e1;
  }
  .chip:hover { border-color: var(--cyan); color: #030712; background: var(--cyan); }
  .feed-panel { display: flex; flex-direction: column; height: 560px; }
  .feed-title { font-size: 0.82rem; letter-spacing: 0.2em; color: var(--cyan); margin-bottom: 14px; display: flex; justify-content: space-between; }
  .feed { flex: 1; overflow-y: auto; display: flex; flex-direction: column; gap: 10px; padding-right: 4px; }
  .msg {
    padding: 11px 14px; border-radius: 12px; font-size: 0.9rem; line-height: 1.4;
    border: 1px solid rgba(148, 163, 184, 0.14);
    background: rgba(15, 23, 42, 0.6);
  }
  .msg.user { border-left: 3px solid var(--amber); }
  .msg.jarvis { border-left: 3px solid var(--cyan); background: rgba(8, 47, 73, 0.35); }
  .msg-meta { display: flex; justify-content: space-between; font-size: 0.68rem; color: var(--muted); margin-bottom: 4px; letter-spacing: 0.1em; }
  .badge { color: var(--cyan); font-weight: 700; }
</style>
</head>
<body>
<div class="grid-bg"></div>
<header>
  <div class="brand"><div class="dot" id="statusDot"></div> J.A.R.V.I.S. // NEURAL HUD</div>
  <div class="telemetry">
    <span>TIME <strong id="clock">--:--:--</strong></span>
    <span>AI <strong id="aiFlag">OFF</strong></span>
    <span>NEWS <strong id="newsFlag">OFF</strong></span>
    <span>AUDIO <strong>HYBRID</strong></span>
  </div>
</header>
<main>
  <section class="panel core-panel">
    <div class="canvas-wrap">
      <canvas id="reactor" width="320" height="320"></canvas>
      <div class="core-label">
        <div class="core-status" id="coreStatus">STANDBY</div>
        <div class="core-sub">MARK VII INTERFACE</div>
      </div>
    </div>
    <div class="reply-box" id="replyBox">Initializing Jarvis.... All subsystems online.</div>
    <div class="controls">
      <button id="micBtn" class="mic-btn" title="Browser Voice Recognition">🎤 VOICE</button>
      <input id="cmdInput" type="text" placeholder="Type a command or say 'Jarvis'..." />
      <button id="sendBtn">EXECUTE</button>
    </div>
    <div class="chips">
      <button class="chip" data-cmd="Open YouTube">Open YouTube</button>
      <button class="chip" data-cmd="Open Google">Open Google</button>
      <button class="chip" data-cmd="Play skyfall">Play Skyfall</button>
      <button class="chip" data-cmd="Play believer">Play Believer</button>
      <button class="chip" data-cmd="What time is it?">Time</button>
      <button class="chip" data-cmd="Latest news">News</button>
    </div>
  </section>
  <section class="panel feed-panel">
    <div class="feed-title"><span>// NEURAL TRANSCRIPT</span><span id="msgCount">1 ENTRY</span></div>
    <div class="feed" id="feed"></div>
  </section>
</main>
<script>
const canvas = document.getElementById('reactor');
const ctx = canvas.getContext('2d');
let angle = 0;
let currentStatus = 'STANDBY';

const statusColor = () => {
  if (currentStatus === 'LISTENING') return '#10b981';
  if (currentStatus === 'THINKING') return '#f59e0b';
  if (currentStatus === 'SPEAKING') return '#22d3ee';
  return '#38bdf8';
};

function drawReactor() {
  const cx = 160, cy = 160;
  ctx.clearRect(0, 0, 320, 320);
  const col = statusColor();
  const speed = currentStatus === 'THINKING' ? 0.045 : currentStatus === 'SPEAKING' ? 0.032 : 0.012;
  angle += speed;

  // Outer glow
  const grad = ctx.createRadialGradient(cx, cy, 40, cx, cy, 150);
  grad.addColorStop(0, col + '33');
  grad.addColorStop(1, 'transparent');
  ctx.fillStyle = grad;
  ctx.beginPath(); ctx.arc(cx, cy, 150, 0, Math.PI * 2); ctx.fill();

  // Rotating segmented ring 1
  ctx.save(); ctx.translate(cx, cy); ctx.rotate(angle);
  ctx.strokeStyle = col; ctx.lineWidth = 3;
  for (let i = 0; i < 6; i++) {
    ctx.beginPath(); ctx.arc(0, 0, 128, i * Math.PI/3 + 0.1, i * Math.PI/3 + 0.85); ctx.stroke();
  }
  ctx.restore();

  // Counter-rotating dashed ring 2
  ctx.save(); ctx.translate(cx, cy); ctx.rotate(-angle * 1.4);
  ctx.strokeStyle = col + 'aa'; ctx.lineWidth = 2; ctx.setLineDash([8, 10]);
  ctx.beginPath(); ctx.arc(0, 0, 106, 0, Math.PI * 2); ctx.stroke();
  ctx.restore();

  // Pulsing core ring
  const pulse = currentStatus === 'SPEAKING' ? Math.sin(angle * 8) * 6 : Math.sin(angle * 3) * 3;
  ctx.strokeStyle = col; ctx.lineWidth = 4; ctx.setLineDash([]);
  ctx.beginPath(); ctx.arc(cx, cy, 80 + pulse, 0, Math.PI * 2); ctx.stroke();

  // Inner subtle ring
  ctx.strokeStyle = col + '66'; ctx.lineWidth = 1.5;
  ctx.beginPath(); ctx.arc(cx, cy, 64, 0, Math.PI * 2); ctx.stroke();

  requestAnimationFrame(drawReactor);
}
drawReactor();

function updateClock() {
  document.getElementById('clock').textContent = new Date().toLocaleTimeString();
}
setInterval(updateClock, 1000); updateClock();

function renderState(s) {
  currentStatus = s.status || 'STANDBY';
  const col = statusColor();
  document.getElementById('coreStatus').textContent = currentStatus;
  document.getElementById('coreStatus').style.color = col;
  document.getElementById('statusDot').style.background = col;
  document.getElementById('replyBox').textContent = s.last_response || '';
  document.getElementById('aiFlag').textContent = s.openai_configured ? 'ONLINE' : 'SET KEY';
  document.getElementById('newsFlag').textContent = s.news_configured ? 'ONLINE' : 'SET KEY';
  const feed = document.getElementById('feed');
  feed.innerHTML = '';
  (s.history || []).slice().reverse().forEach(item => {
    const div = document.createElement('div');
    div.className = 'msg ' + item.role;
    div.innerHTML = `<div class="msg-meta"><span class="badge">${item.role.toUpperCase()} · ${item.tag}</span><span>${item.time}</span></div><div>${item.text}</div>`;
    feed.appendChild(div);
  });
  document.getElementById('msgCount').textContent = (s.history || []).length + ' ENTRIES';
}

async function poll() {
  try {
    const r = await fetch('/api/status');
    if (r.ok) renderState(await r.json());
  } catch (e) {}
}
setInterval(poll, 1500); poll();

async function sendCommand(text, source='HUD') {
  if (!text.trim()) return;
  const r = await fetch('/api/command', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ command: text, source })
  });
  if (r.ok) {
    const data = await r.json();
    renderState(data.state);
  }
}

document.getElementById('sendBtn').onclick = () => {
  const input = document.getElementById('cmdInput');
  sendCommand(input.value, 'HUD');
  input.value = '';
};
document.getElementById('cmdInput').addEventListener('keydown', e => {
  if (e.key === 'Enter') document.getElementById('sendBtn').click();
});
document.querySelectorAll('.chip').forEach(btn => {
  btn.onclick = () => sendCommand(btn.dataset.cmd, 'QUICK');
});

// Continuous Browser Web Speech API (never stops until you toggle off or say "stop listening"/"goodbye")
const micBtn = document.getElementById('micBtn');
const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
let alwaysOn = false;
if (SpeechRecognition) {
  const rec = new SpeechRecognition();
  rec.lang = 'en-US';
  rec.continuous = false;
  rec.interimResults = false;
  rec.onstart = () => {
    micBtn.classList.add('active');
    micBtn.textContent = '🟢 LIVE';
    currentStatus = 'LISTENING';
    document.getElementById('coreStatus').textContent = 'LISTENING';
  };
  rec.onend = () => {
    if (alwaysOn) {
      setTimeout(() => { try { rec.start(); } catch (e) {} }, 250);
    } else {
      micBtn.classList.remove('active');
      micBtn.textContent = '🎤 VOICE';
    }
  };
  rec.onresult = (e) => {
    const transcript = e.results[0][0].transcript.trim();
    if (!transcript) return;
    if (/\b(stop listening|goodbye|exit|quit)\b/i.test(transcript)) {
      alwaysOn = false;
    }
    sendCommand(transcript, 'VOICE');
  };
  micBtn.onclick = () => {
    alwaysOn = !alwaysOn;
    if (alwaysOn) {
      try { rec.start(); } catch (e) {}
    } else {
      try { rec.stop(); } catch (e) {}
    }
  };
} else {
  micBtn.textContent = 'MIC N/A';
  micBtn.disabled = true;
}
</script>
</body>
</html>
"""


class JarvisHandler(BaseHTTPRequestHandler):
    def log_message(self, format: str, *args) -> None:
        return

    def _send_json(self, payload: dict, code: int = 200) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        path = urlparse(self.path).path
        if path == "/":
            body = HUD_HTML.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        elif path == "/api/status":
            self._send_json(state.snapshot())
        else:
            self._send_json({"error": "Not found"}, 404)

    def do_POST(self) -> None:
        if urlparse(self.path).path == "/api/command":
            length = int(self.headers.get("Content-Length", 0))
            raw = self.rfile.read(length).decode("utf-8") if length else "{}"
            try:
                data = json.loads(raw)
            except json.JSONDecodeError:
                self._send_json({"error": "Invalid JSON"}, 400)
                return
            result = process_command(data.get("command", ""), data.get("source", "HUD"))
            self._send_json(result)
        else:
            self._send_json({"error": "Not found"}, 404)


def start_hud_server(host: str = "127.0.0.1", port: int = 5055) -> ThreadingHTTPServer:
    server = ThreadingHTTPServer((host, port), JarvisHandler)
    return server
