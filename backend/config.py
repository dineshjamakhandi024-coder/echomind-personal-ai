"""Environment configuration for EchoMind AI backend."""

from pathlib import Path
import os
import secrets
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)


def _load_or_create_secret() -> str:
    env_secret = os.getenv("ECHOMIND_SESSION_SECRET", "").strip()
    if env_secret:
        return env_secret
    secret_file = DATA_DIR / ".session_secret"
    if secret_file.exists():
        stored = secret_file.read_text(encoding="utf-8").strip()
        if stored:
            return stored
    generated = secrets.token_urlsafe(48)
    secret_file.write_text(generated, encoding="utf-8")
    return generated


HOST = os.getenv("ECHOMIND_HOST", "127.0.0.1")
PORT = int(os.getenv("ECHOMIND_PORT", "8000"))

SSL_CERTFILE = os.getenv("ECHOMIND_SSL_CERT", "").strip()
SSL_KEYFILE = os.getenv("ECHOMIND_SSL_KEY", "").strip()
if SSL_CERTFILE and not Path(SSL_CERTFILE).is_absolute():
    SSL_CERTFILE = str(BASE_DIR / SSL_CERTFILE)
if SSL_KEYFILE and not Path(SSL_KEYFILE).is_absolute():
    SSL_KEYFILE = str(BASE_DIR / SSL_KEYFILE)
HTTPS_ENABLED = bool(SSL_CERTFILE and SSL_KEYFILE and Path(SSL_CERTFILE).is_file() and Path(SSL_KEYFILE).is_file())

DB_PATH = Path(os.getenv("ECHOMIND_DB_PATH", str(DATA_DIR / "echomind.db")))
if not DB_PATH.is_absolute():
    DB_PATH = BASE_DIR / DB_PATH
DB_PATH.parent.mkdir(parents=True, exist_ok=True)

SESSION_SECRET = _load_or_create_secret()
SESSION_COOKIE_NAME = "echomind_session"
SESSION_TTL_DEFAULT_SEC = 60 * 60 * 12        # 12 hours
SESSION_TTL_REMEMBER_SEC = 60 * 60 * 24 * 14  # 14 days
SESSION_IDLE_TIMEOUT_SEC = int(os.getenv("ECHOMIND_SESSION_IDLE_SEC", str(30 * 60)))  # 30 min inactivity logout
COOKIE_SECURE = os.getenv("ECHOMIND_COOKIE_SECURE", "true" if HTTPS_ENABLED else "false").lower() == "true"

OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434").rstrip("/")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "").strip()
OLLAMA_EMBED_MODEL = os.getenv("OLLAMA_EMBED_MODEL", "all-minilm").strip()
OLLAMA_TIMEOUT_SEC = float(os.getenv("OLLAMA_TIMEOUT_SEC", "120"))
OLLAMA_KEEP_ALIVE = os.getenv("OLLAMA_KEEP_ALIVE", "5m").strip()
GENERATED_MAX_AGE_DAYS = int(os.getenv("ECHOMIND_GENERATED_MAX_AGE_DAYS", "14"))
MAX_UPLOAD_BYTES = int(os.getenv("ECHOMIND_MAX_UPLOAD_BYTES", str(20 * 1024 * 1024)))

CORS_ORIGINS = [
    origin.strip()
    for origin in os.getenv("CORS_ORIGINS", "http://127.0.0.1:8000,http://localhost:8000").split(",")
    if origin.strip()
]
