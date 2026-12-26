from __future__ import annotations

import os
from pathlib import Path
from dotenv import load_dotenv

# Always resolve backend/.env using absolute path relative to this file
# so it works regardless of the directory uvicorn is launched from.
BASE_DIR = Path(__file__).resolve().parent.parent
BACKEND_ENV_PATH = (BASE_DIR / ".env").resolve()
ROOT_ENV_PATH = (BASE_DIR.parent / ".env").resolve()

if BACKEND_ENV_PATH.exists():
    load_dotenv(dotenv_path=BACKEND_ENV_PATH, override=True)
if ROOT_ENV_PATH.exists() and not os.getenv("GROQ_API_KEY", "").strip():
    load_dotenv(dotenv_path=ROOT_ENV_PATH, override=False)


def _clean_secret(value: str | None) -> str:
    if not value:
        return ""
    cleaned = value.strip()
    if len(cleaned) >= 2 and cleaned[0] == cleaned[-1] and cleaned[0] in ("'", '"'):
        cleaned = cleaned[1:-1].strip()
    return cleaned


def mask_api_key(key: str | None) -> str | None:
    cleaned = _clean_secret(key)
    if not cleaned:
        return None
    if len(cleaned) <= 8:
        return "****"
    return f"{cleaned[:4]}...{cleaned[-4:]}"


class Settings:
    PROJECT_NAME: str = "MedExplain"
    PROJECT_SUBTITLE: str = (
        "GenAI-Based Medical Report Understanding, Health History & Medicine Reminder System"
    )
    VERSION: str = "1.0.0"

    ENV_PATH: Path = BACKEND_ENV_PATH

    # Groq (OpenAI-compatible API)
    GROQ_API_KEY: str = _clean_secret(os.getenv("GROQ_API_KEY", ""))
    GROQ_BASE_URL: str = (
        os.getenv("GROQ_BASE_URL", "https://api.groq.com/openai/v1").strip().rstrip("/")
        or "https://api.groq.com/openai/v1"
    )
    GROQ_TEXT_MODEL: str = (
        os.getenv("GROQ_TEXT_MODEL", "openai/gpt-oss-120b").strip()
        or "openai/gpt-oss-120b"
    )
    GROQ_VISION_MODEL: str = (
        os.getenv("GROQ_VISION_MODEL", "meta-llama/llama-4-scout-17b-16e-instruct").strip()
        or "meta-llama/llama-4-scout-17b-16e-instruct"
    )

    JWT_SECRET_KEY: str = os.getenv(
        "JWT_SECRET_KEY", "medexplain-dev-secret-change-in-production-2026"
    ).strip()
    JWT_ALGORITHM: str = os.getenv("JWT_ALGORITHM", "HS256").strip()
    JWT_EXPIRE_MINUTES: int = int(os.getenv("JWT_EXPIRE_MINUTES", "10080"))

    DATABASE_URL: str = os.getenv("DATABASE_URL", "").strip()
    UPLOAD_DIR: Path = Path(os.getenv("UPLOAD_DIR", str(BASE_DIR / "data" / "uploads")))
    CHROMA_DIR: Path = Path(os.getenv("CHROMA_DIR", str(BASE_DIR / "data" / "chroma")))

    CORS_ORIGINS: list[str] = [
        o.strip()
        for o in os.getenv(
            "CORS_ORIGINS",
            "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000",
        ).split(",")
        if o.strip()
    ]

    MAX_UPLOAD_MB: int = int(os.getenv("MAX_UPLOAD_MB", "15"))

    def __init__(self) -> None:
        if not self.DATABASE_URL:
            db_path = (BASE_DIR / "data" / "medexplain.db").resolve()
            self.DATABASE_URL = f"sqlite:///{db_path.as_posix()}"
        elif self.DATABASE_URL.startswith("sqlite:///") and not self.DATABASE_URL.startswith("sqlite:///:memory:"):
            raw_db_path = self.DATABASE_URL[len("sqlite:///"):]
            p = Path(raw_db_path)
            if not p.is_absolute():
                resolved_db = (BASE_DIR / p).resolve()
                resolved_db.parent.mkdir(parents=True, exist_ok=True)
                self.DATABASE_URL = f"sqlite:///{resolved_db.as_posix()}"
        if not self.UPLOAD_DIR.is_absolute():
            self.UPLOAD_DIR = (BASE_DIR / self.UPLOAD_DIR).resolve()
        if not self.CHROMA_DIR.is_absolute():
            self.CHROMA_DIR = (BASE_DIR / self.CHROMA_DIR).resolve()
        (BASE_DIR / "data").mkdir(parents=True, exist_ok=True)
        self.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
        self.CHROMA_DIR.mkdir(parents=True, exist_ok=True)

    @property
    def groq_configured(self) -> bool:
        key = _clean_secret(self.GROQ_API_KEY)
        return bool(key and not key.lower().startswith("your_"))

    @property
    def groq_key_masked(self) -> str | None:
        return mask_api_key(self.GROQ_API_KEY) if self.groq_configured else None

    @property
    def llm_configured(self) -> bool:
        return self.groq_configured


settings = Settings()
