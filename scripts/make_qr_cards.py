"""Makes a printable page of QR cards, one per spot in data/zones.json.

Usage:
  python scripts/make_qr_cards.py https://your-demo-host.example
  python scripts/make_qr_cards.py http://192.168.1.20:8000 cards.html
Each card encodes <base>/?spot=<id> and names the spot, so people who
do not scan still see where they are. Run it again whenever the demo
address changes (a Cloudflare quick tunnel gets a new one each time).
"""

import html
import sys
from pathlib import Path

import qrcode
import qrcode.image.svg

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app import kb  # noqa: E402

BASE_ARG, OUT_ARG = 1, 2  # Positions of the arguments.

PAGE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>Ask the Airport · QR cards</title>
<style>
  body {{ font-family: system-ui, sans-serif; color: #2E3F42; margin: 0; }}
  .card {{ width: 90mm; margin: 8mm auto; padding: 8mm; border: 2px solid #2E3F42;
          border-radius: 6mm; text-align: center; break-inside: avoid; }}
  .card svg {{ width: 60mm; height: 60mm; }}
  h1 {{ font-size: 7mm; margin: 0 0 2mm; }}
  h2 {{ font-size: 5mm; margin: 3mm 0 1mm; }}
  p {{ font-size: 3.4mm; margin: 1mm 0; }}
  .note {{ color: #50656b; }}
</style></head><body>
{cards}
</body></html>
"""

CARD = """<section class="card">
  <h1>Ask the Airport</h1>
  <p>Scan for directions from here</p>
  {svg}
  <h2>{name}</h2>
  <p>Level {level} · {level_name}</p>
  <p class="note">Hackathon prototype, not an official Schiphol service</p>
</section>"""


def qr_svg(url: str) -> str:
    """Returns the QR code of a URL as an inline SVG element."""
    image = qrcode.make(url, image_factory=qrcode.image.svg.SvgPathImage, border=2)
    return image.to_string(encoding="unicode")


def main() -> None:
    """Writes the cards for every spot to the output file."""
    if len(sys.argv) <= BASE_ARG or not sys.argv[BASE_ARG].startswith(("http://", "https://")):
        sys.exit(__doc__)
    base = sys.argv[BASE_ARG].rstrip("/")
    out = Path(sys.argv[OUT_ARG] if len(sys.argv) > OUT_ARG else "qr-cards.html")
    cards = [
        CARD.format(
            svg=qr_svg(f"{base}/?spot={spot_id}"),
            name=html.escape(spot["name"]),
            level=spot["level"],
            level_name=html.escape(kb.level_name(spot["level"])),
        )
        for spot_id, spot in kb.zones()["spots"].items()
    ]
    out.write_text(PAGE.format(cards="\n".join(cards)), encoding="utf-8")
    print(f"wrote {len(cards)} cards for {base} to {out}")


if __name__ == "__main__":
    main()
