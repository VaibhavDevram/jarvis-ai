import threading
import uvicorn

from backend.assistant import process_command, speak
from backend.config import logger, settings
from backend.security import SESSION_TOKEN
from backend.server import app


def main() -> None:
    config = uvicorn.Config(
        app=app,
        host=settings.host,
        port=settings.port,
        log_level=settings.log_level.lower(),
    )
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()

    print("=" * 64)
    print("  J.A.R.V.I.S. // PHASE 1 BACKEND ONLINE")
    print(f"  HTTP API      : http://{settings.host}:{settings.port}")
    print(f"  WebSocket     : ws://{settings.host}:{settings.port}/ws?token={SESSION_TOKEN}")
    print(f"  Session Token : {SESSION_TOKEN}")
    print("  (Bound to 127.0.0.1 only | Origin & token enforced)")
    print("=" * 64)

    speak("Initializing Jarvis. Secure backend is online.", async_mode=True)

    try:
        while True:
            cmd = input("\nYou > ").strip()
            if not cmd:
                continue
            process_command(cmd, source="CLI")
            if cmd.lower() in ("exit", "quit", "stop jarvis", "goodbye"):
                break
    except (KeyboardInterrupt, EOFError):
        pass
    finally:
        logger.info("Stopping Jarvis backend...")
        server.should_exit = True


if __name__ == "__main__":
    main()
