"""Sends one request to the Schiphol Flight API v4 and shows the answer.

Usage:
  python scripts/probe_schiphol.py            # first page of departures
  python scripts/probe_schiphol.py KL1001     # one flight by number
Uses the same OAuth token code as the app, prints the status and the
fields (never the keys) and saves the raw JSON to
data/cache/schiphol_sample.json.
"""

import asyncio
import json
import sys
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app import config  # noqa: E402
from app.schiphol import TokenProvider  # noqa: E402

OUT = config.DATA / "cache" / "schiphol_sample.json"


async def main() -> None:
    """Gets a token, sends one request and saves the answer."""
    if not config.schiphol_configured():
        sys.exit("Set SCHIPHOL_CLIENT_ID and SCHIPHOL_CLIENT_SECRET in .env")
    params: dict[str, str] = (
        {"flightName": sys.argv[1]} if len(sys.argv) > 1 else {"flightDirection": "D", "page": "0"}
    )
    async with httpx.AsyncClient(timeout=20) as client:
        token = await TokenProvider(client).get()
        print("token: OK")
        r = await client.get(
            config.SCHIPHOL_API_URL + "/flights",
            params=params,
            headers={"Authorization": f"Bearer {token}", "Accept": "application/json"},
        )
    print(f"GET /flights {params} -> HTTP {r.status_code}")
    if r.status_code != httpx.codes.OK:
        sys.exit("body: " + r.text[:300])
    data = r.json()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    flights = data.get("flights", [])
    print(f"saved {len(flights)} flights to {OUT}")
    if flights:
        print("fields:", sorted({k for f in flights for k in f}))
    print(
        "rate limits:",
        {k: v for k, v in r.headers.items() if k.lower().startswith("x-ratelimit-limit")},
    )


if __name__ == "__main__":
    asyncio.run(main())
