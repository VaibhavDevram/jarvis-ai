import logging
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import List

from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parent.parent
load_dotenv(ROOT_DIR / ".env")


def _parse_origins(raw: str) -> List[str]:
    return [o.strip() for o in raw.split(",") if o.strip()]


@dataclass(frozen=True)
class Settings:
    host: str = os.getenv("JARVIS_HOST", "127.0.0.1")
    port: int = int(os.getenv("JARVIS_PORT", "8765"))
    log_level: str = os.getenv("JARVIS_LOG_LEVEL", "INFO").upper()
    openai_api_key: str = os.getenv("OPENAI_API_KEY", "")
    openai_base_url: str = os.getenv("OPENAI_BASE_URL", "")
    openai_model: str = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
    news_api_key: str = os.getenv("NEWS_API_KEY", "")
    allowed_origins: List[str] = field(
        default_factory=lambda: _parse_origins(
            os.getenv(
                "JARVIS_ALLOWED_ORIGINS",
                "http://127.0.0.1:8765,http://localhost:8765,null",
            )
        )
    )


settings = Settings()


def configure_logging() -> logging.Logger:
    logging.basicConfig(
        level=getattr(logging, settings.log_level, logging.INFO),
        format="%(asctime)s | %(levelname)-7s | %(name)s | %(message)s",
    )
    return logging.getLogger("jarvis")


logger = configure_logging()
