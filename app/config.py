"""Settings from environment variables and the optional .env file."""

import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
load_dotenv(ROOT / ".env")

# Schiphol developer portal (2026): OAuth2 client credentials are
# exchanged for a 30-minute bearer token.
# SCHIPHOL_APP_ID / SCHIPHOL_APP_KEY are the old names, still accepted.
SCHIPHOL_CLIENT_ID = os.getenv("SCHIPHOL_CLIENT_ID") or os.getenv("SCHIPHOL_APP_ID", "")
SCHIPHOL_CLIENT_SECRET = os.getenv("SCHIPHOL_CLIENT_SECRET") or os.getenv("SCHIPHOL_APP_KEY", "")
SCHIPHOL_API_URL = os.getenv(
    "SCHIPHOL_API_URL", "https://api.schiphol.nl/public/public-flights/v4"
)
SCHIPHOL_TOKEN_URL = os.getenv("SCHIPHOL_TOKEN_URL", "https://api.auth.schiphol.nl/oauth/token")
SCHIPHOL_AUDIENCE = os.getenv("SCHIPHOL_AUDIENCE", "https://api.schiphol.nl/public")

LLM_ENABLED = os.getenv("LLM_ENABLED", "false").strip().casefold() in {"1", "true", "yes", "on"}
LLM_BASE_URL = os.getenv("LLM_BASE_URL", "").strip().rstrip("/")
LLM_API_KEY = os.getenv("LLM_API_KEY", "")
LLM_MODEL = os.getenv("LLM_MODEL", "").strip()

STALE_AFTER_SECONDS = 10 * 60
SPOT_FRESH_MINUTES = 20


def schiphol_configured() -> bool:
    """Whether Schiphol API keys are set."""
    return bool(SCHIPHOL_CLIENT_ID and SCHIPHOL_CLIENT_SECRET)


def llm_configured() -> bool:
    """Whether an LLM endpoint is set."""
    return bool(LLM_BASE_URL and LLM_MODEL)
