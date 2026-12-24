"""Settings, read once from the environment / .env file."""
import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env")

DATA_DIR = Path(os.getenv("DATAPILOT_DATA_DIR", ROOT / "data"))
UPLOAD_DIR = DATA_DIR / "uploads"
DB_PATH = DATA_DIR / "datapilot.db"
SAMPLES_DIR = ROOT / "samples"
FRONTEND_DIST = ROOT / "frontend" / "dist"

MAX_UPLOAD_MB = int(os.getenv("MAX_UPLOAD_MB", "20"))
MAX_ROWS = 200_000
MAX_RETRIES = 1  # how many times the Critic may send work back

LLM_PROVIDER = os.getenv("LLM_PROVIDER", "mock").strip().lower()
LLM_MODEL = os.getenv("LLM_MODEL", "").strip()
# Used when the main provider fails: a local Qwen model through Ollama. Set to "none" to turn it off.
LLM_FALLBACK = os.getenv("LLM_FALLBACK", "ollama").strip().lower()
LLM_FALLBACK_MODEL = os.getenv("LLM_FALLBACK_MODEL", "").strip()
GEMINI_THINKING = os.getenv("GEMINI_THINKING", "low").strip().lower()
LLM_TIMEOUT = float(os.getenv("LLM_TIMEOUT", "45"))
