import { createOrb } from "./orb.js";

const anchor = document.getElementById("anchor");
const orbShell = document.getElementById("orb-shell");
const statePill = document.getElementById("state-pill");
const feed = document.getElementById("feed");
const cmdInput = document.getElementById("cmd-input");
const sendBtn = document.getElementById("send-btn");
const collapseBtn = document.getElementById("collapse-btn");
const settingsBtn = document.getElementById("settings-btn");
const settingsDrawer = document.getElementById("settings-drawer");
const opacityRange = document.getElementById("opacity-range");
const posSelect = document.getElementById("pos-select");
const tokenInput = document.getElementById("token-input");
const voiceToggle = document.getElementById("voice-toggle");
const micToggle = document.getElementById("mic-toggle");
const connectBtn = document.getElementById("connect-btn");
const bootOverlay = document.getElementById("boot-overlay");

const orb = createOrb(document.getElementById("orb-canvas"));
let ws = null;
let expanded = false;

// Cinematic boot sequence (< 2 seconds)
setTimeout(() => bootOverlay.classList.add("done"), 1400);

// Click-through toggle: only capture mouse when hovering the orb/HUD
anchor.addEventListener("mouseenter", () => window.jarvisHost?.setIgnoreMouse(false));
anchor.addEventListener("mouseleave", () => window.jarvisHost?.setIgnoreMouse(true));

function setExpanded(value) {
  expanded = value;
  anchor.classList.toggle("active", expanded);
  anchor.classList.toggle("idle", !expanded);
}

orbShell.addEventListener("click", () => setExpanded(!expanded));
collapseBtn.addEventListener("click", () => setExpanded(false));
settingsBtn.addEventListener("click", () => settingsDrawer.classList.toggle("hidden"));

opacityRange.addEventListener("input", () => {
  document.documentElement.style.setProperty("--hud-opacity", opacityRange.value);
});
posSelect.addEventListener("change", () => {
  anchor.classList.remove("pos-br", "pos-bl", "pos-tr", "pos-tl");
  anchor.classList.add(posSelect.value);
});

function setStatus(status) {
  const s = (status || "IDLE").toUpperCase();
  statePill.textContent = s;
  orb.setState(s);
}

function appendEntry(entry) {
  const div = document.createElement("div");
  div.className = `msg ${entry.role}`;
  div.textContent = entry.text;
  feed.appendChild(div);
  feed.scrollTop = feed.scrollHeight;
}

function connectWs(tokenOverride) {
  if (ws) {
    try { ws.close(); } catch {}
  }
  const token = (tokenOverride ?? tokenInput.value.trim() ?? window.jarvisHost?.defaultToken ?? "").trim();
  const baseUrl = window.jarvisHost?.defaultWsUrl || "ws://127.0.0.1:8765/ws";
  if (!token) {
    appendEntry({ role: "jarvis", text: "Paste the session token in Settings to connect." });
    return;
  }
  ws = new WebSocket(`${baseUrl}?token=${encodeURIComponent(token)}`);
  ws.onopen = () => {
    appendEntry({ role: "jarvis", text: "Connected to backend. Type 'Jarvis <command>' below." });
  };
  ws.onmessage = (event) => {
    const msg = JSON.parse(event.data);
    if (msg.type === "snapshot") {
      feed.innerHTML = "";
      setStatus(msg.data.status);
      (msg.data.history || []).forEach(appendEntry);
    } else if (msg.type === "status") {
      setStatus(msg.data.status);
    } else if (msg.type === "entry") {
      appendEntry(msg.data);
    }
  };
  ws.onerror = () => setStatus("ERROR");
}

function sendCommand() {
  const text = cmdInput.value.trim();
  if (!text) return;
  cmdInput.value = "";
  if (ws && ws.readyState === WebSocket.OPEN) {
    ws.send(JSON.stringify({ command: text, source: "HUD", speak: voiceToggle.checked }));
  } else {
    appendEntry({ role: "jarvis", text: "Not connected to backend yet. Open Settings and reconnect." });
  }
}

sendBtn.addEventListener("click", sendCommand);
cmdInput.addEventListener("keydown", (e) => {
  if (e.key === "Enter") sendCommand();
});
connectBtn.addEventListener("click", () => connectWs());
voiceToggle.addEventListener("change", () => {
  appendEntry({
    role: "jarvis",
    text: voiceToggle.checked ? "Voice output enabled." : "Voice output muted.",
  });
  if (!voiceToggle.checked) {
    const token = (tokenInput.value.trim() || window.jarvisHost?.defaultToken || "").trim();
    if (token) {
      fetch("http://127.0.0.1:8765/api/voice/stop", {
        method: "POST",
        headers: { "X-Jarvis-Token": token },
      }).catch(() => {});
    }
  }
});
micToggle.addEventListener("change", async () => {
  const token = (tokenInput.value.trim() || window.jarvisHost?.defaultToken || "").trim();
  if (!token) {
    appendEntry({ role: "jarvis", text: "Paste the session token in Settings first." });
    micToggle.checked = false;
    return;
  }
  const endpoint = micToggle.checked ? "/api/mic/start" : "/api/mic/stop";
  try {
    const res = await fetch(`http://127.0.0.1:8765${endpoint}`, {
      method: "POST",
      headers: { "X-Jarvis-Token": token },
    });
    const data = await res.json();
    if (micToggle.checked && !data.running) {
      appendEntry({ role: "jarvis", text: data.error || "Could not start mic." });
      micToggle.checked = false;
    }
  } catch (err) {
    appendEntry({ role: "jarvis", text: "Failed to toggle mic on backend." });
    micToggle.checked = false;
  }
});

if (window.jarvisHost?.defaultToken) {
  tokenInput.value = window.jarvisHost.defaultToken;
  connectWs(window.jarvisHost.defaultToken);
} else {
  appendEntry({ role: "jarvis", text: "Click ⚙ and paste the session token from main.py to connect." });
}
