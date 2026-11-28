import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
load_dotenv(ROOT / ".env")

SCHIPHOL_BASE_URL = os.getenv("SCHIPHOL_BASE_URL", "https://api.schiphol.nl/public-flights")
SCHIPHOL_APP_ID = os.getenv("SCHIPHOL_APP_ID", "")
SCHIPHOL_APP_KEY = os.getenv("SCHIPHOL_APP_KEY", "")
SCHIPHOL_API_TOKEN = os.getenv("SCHIPHOL_API_TOKEN", "")
SCHIPHOL_POLL_SECONDS = int(os.getenv("SCHIPHOL_POLL_SECONDS", "90"))

LLM_BASE_URL = os.getenv("LLM_BASE_URL", "").rstrip("/")
LLM_API_KEY = os.getenv("LLM_API_KEY", "")
LLM_MODEL = os.getenv("LLM_MODEL", "")

STALE_AFTER_SECONDS = 10 * 60


def schiphol_configured() -> bool:
    return bool(SCHIPHOL_API_TOKEN or (SCHIPHOL_APP_ID and SCHIPHOL_APP_KEY))


def llm_configured() -> bool:
    return bool(LLM_BASE_URL and LLM_MODEL)
