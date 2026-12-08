"""Central configuration. Secrets come from environment variables / .env, never from code."""
import os
from pathlib import Path

try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:  # python-dotenv is optional
    pass

BASE_DIR = Path(__file__).resolve().parent
DOMAINS_DIR = BASE_DIR / "domains"

# Explicit origins (required when allow_credentials=True). Comma-separated in .env.
ALLOWED_ORIGINS = [
    o.strip()
    for o in os.getenv("ALLOWED_ORIGINS", "http://localhost:3000,http://localhost:5173").split(",")
    if o.strip()
]

# LLM (Claude). Without a key the system still runs, but claim checking is skipped
# and verification honestly reports "insufficient".
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
LLM_MODEL = os.getenv("LLM_MODEL", "claude-haiku-4-5-20251001")
LLM_TIMEOUT_S = float(os.getenv("LLM_TIMEOUT_S", "30"))

SEARCH_TIMEOUT_S = float(os.getenv("SEARCH_TIMEOUT_S", "15"))
MAX_SEARCH_RESULTS = int(os.getenv("MAX_SEARCH_RESULTS", "8"))

MAX_IMAGE_BYTES = int(os.getenv("MAX_IMAGE_BYTES", str(5 * 1024 * 1024)))
ALLOWED_IMAGE_TYPES = {"image/jpeg", "image/png", "image/webp", "image/gif"}
# Local File Storage
UPLOAD_DIR = BASE_DIR / "uploads"

# Audio upload settings
MAX_AUDIO_BYTES = 10 * 1024 * 1024

ALLOWED_AUDIO_TYPES = {
    "audio/mpeg",
    "audio/wav",
    "audio/mp4",
    "audio/webm",
    "audio/ogg",
}