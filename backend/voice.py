import asyncio
import os
import threading
from typing import Callable, Optional

import pygame
import pyttsx3

from backend.config import logger
from backend.state import state

# Natural British male voice for edge-tts
DEFAULT_VOICE = os.getenv("JARVIS_VOICE", "en-GB-RyanNeural")


class VoiceEngine:
    """Hybrid TTS (edge-tts + pyttsx3 fallback) with barge-in interrupt & echo gate."""

    def __init__(self, voice: str = DEFAULT_VOICE) -> None:
        self.voice = voice
        self._lock = threading.Lock()
        self._stop_event = threading.Event()
        self._speaking = False
        self._pyttsx3_engine = None
        try:
            self._pyttsx3_engine = pyttsx3.init()
        except Exception:
            pass

    @property
    def is_speaking(self) -> bool:
        return self._speaking

    def interrupt(self) -> None:
        """Immediately stop current speech output (barge-in)."""
        self._stop_event.set()
        try:
            if pygame.mixer.get_init() and pygame.mixer.music.get_busy():
                pygame.mixer.music.stop()
                pygame.mixer.music.unload()
        except Exception:
            pass
        if self._pyttsx3_engine is not None:
            try:
                self._pyttsx3_engine.stop()
            except Exception:
                pass
        self._speaking = False
        state.set_status("IDLE")

    def _speak_pyttsx3(self, text: str) -> None:
        if self._pyttsx3_engine is None:
            return
        try:
            self._pyttsx3_engine.say(text)
            self._pyttsx3_engine.runAndWait()
        except Exception as exc:
            logger.warning("pyttsx3 fallback failed: %s", exc)

    def _synthesize_edge_tts(self, text: str, output_path: str) -> bool:
        try:
            import edge_tts

            async def _gen() -> None:
                communicate = edge_tts.Communicate(text, self.voice)
                await communicate.save(output_path)

            asyncio.run(_gen())
            return os.path.exists(output_path)
        except Exception as exc:
            logger.warning("edge-tts unavailable (%s); falling back to pyttsx3.", exc)
            return False

    def speak(self, text: str, async_mode: bool = True) -> None:
        if not text:
            return
        self.interrupt()
        self._stop_event.clear()

        def _run() -> None:
            with self._lock:
                self._speaking = True
                state.set_status("SPEAKING")
                temp_file = "temp_jarvis_edge.mp3"
                try:
                    ok = self._synthesize_edge_tts(text, temp_file)
                    if ok and not self._stop_event.is_set():
                        if not pygame.mixer.get_init():
                            pygame.mixer.init()
                        pygame.mixer.music.load(temp_file)
                        pygame.mixer.music.play()
                        while pygame.mixer.music.get_busy() and not self._stop_event.is_set():
                            pygame.time.Clock().tick(20)
                        pygame.mixer.music.unload()
                    elif not self._stop_event.is_set():
                        self._speak_pyttsx3(text)
                except Exception as exc:
                    logger.warning("Playback error, using pyttsx3: %s", exc)
                    if not self._stop_event.is_set():
                        self._speak_pyttsx3(text)
                finally:
                    if os.path.exists(temp_file):
                        try:
                            os.remove(temp_file)
                        except OSError:
                            pass
                    self._speaking = False
                    state.set_status("IDLE")

        if async_mode:
            threading.Thread(target=_run, daemon=True).start()
        else:
            _run()


class OfflineWakeSTT:
    """Optional offline wake-word (openWakeWord) + STT (faster-whisper) pipeline.

    Designed for Python 3.12 with English/Hindi/Hinglish auto-detection.
    Gracefully reports missing packages without crashing the backend.
    """

    def __init__(self, on_command: Callable[[str], None], voice_engine: VoiceEngine) -> None:
        self.on_command = on_command
        self.voice_engine = voice_engine
        self.available = False
        self._reason = ""
        self._check_dependencies()

    def _check_dependencies(self) -> None:
        missing = []
        for pkg in ("openwakeword", "faster_whisper", "sounddevice", "numpy"):
            try:
                __import__(pkg)
            except ImportError:
                missing.append(pkg)
        if missing:
            self.available = False
            self._reason = (
                f"Missing optional voice packages: {', '.join(missing)}. "
                "Recommended on Python 3.12 for full offline wake word + Whisper STT."
            )
            logger.info(self._reason)
        else:
            self.available = True

    def status(self) -> dict:
        return {"available": self.available, "reason": self._reason}

    def start(self) -> dict:
        """Start continuous offline mic listening using sounddevice + faster-whisper."""
        if not self.available:
            return {"running": False, "error": self._reason}
        if getattr(self, "_running", False):
            return {"running": True}

        self._running = True
        self._stop_flag = threading.Event()
        threading.Thread(target=self._loop, daemon=True).start()
        return {"running": True}

    def stop(self) -> dict:
        self._running = False
        if hasattr(self, "_stop_flag"):
            self._stop_flag.set()
        state.set_status("IDLE")
        return {"running": False}

    def _loop(self) -> None:
        import numpy as np
        import sounddevice as sd
        from faster_whisper import WhisperModel

        sample_rate = 16000
        chunk_seconds = 4
        try:
            state.add_entry("jarvis", "Loading offline Whisper model (first time may take a moment)…", "VOICE")
            model = WhisperModel("tiny", device="cpu", compute_type="int8")
            state.add_entry("jarvis", "Mic is LIVE. Say 'Jarvis' followed by your command.", "VOICE")
        except Exception as exc:
            logger.exception("Failed to load faster-whisper: %s", exc)
            state.add_entry("jarvis", f"Mic error: {exc}", "ERROR")
            self._running = False
            return

        while self._running and not self._stop_flag.is_set():
            # Echo gate: never listen while Jarvis is speaking
            if self.voice_engine.is_speaking:
                self._stop_flag.wait(0.25)
                continue
            try:
                state.set_status("LISTENING")
                audio = sd.rec(
                    int(chunk_seconds * sample_rate),
                    samplerate=sample_rate,
                    channels=1,
                    dtype="float32",
                )
                sd.wait()
                if not self._running or self._stop_flag.is_set() or self.voice_engine.is_speaking:
                    continue

                samples = np.squeeze(audio)
                rms = float(np.sqrt(np.mean(samples * samples)))
                logger.info("Mic chunk RMS=%.5f", rms)
                if rms < 0.004:
                    continue

                state.set_status("THINKING")
                segments, _ = model.transcribe(
                    samples,
                    language="en",
                    beam_size=2,
                    vad_filter=True,
                    initial_prompt="Jarvis, hey Jarvis, open YouTube, play believer, what time is it.",
                )
                text = " ".join(seg.text.strip() for seg in segments).strip()
                if text:
                    logger.info("Whisper heard: %s", text)
                    self.on_command(text)
            except Exception as exc:
                logger.warning("Mic loop error: %s", exc)
                self._stop_flag.wait(0.5)

        state.set_status("IDLE")


voice_engine = VoiceEngine()
