const { contextBridge, ipcRenderer } = require("electron");

contextBridge.exposeInMainWorld("jarvisHost", {
  setIgnoreMouse: (ignore) => ipcRenderer.send("set-ignore-mouse", ignore),
  quit: () => ipcRenderer.send("quit-app"),
  defaultWsUrl: process.env.JARVIS_WS_URL || "ws://127.0.0.1:8765/ws",
  defaultToken: process.env.JARVIS_TOKEN || "",
});
