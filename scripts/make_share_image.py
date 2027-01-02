"""Draws icons/share.jpg, the card a link to Home shows (src/dipcast/share_art.py, home). Run it after changing the
card and commit the picture: uv run python scripts/make_share_image.py"""

from pathlib import Path

from dipcast import share_art

ROOT = Path(__file__).resolve().parents[1]

if __name__ == "__main__":
    out = ROOT / "src" / "dipcast" / "site" / "icons" / "share.jpg"
    share_art.save(share_art.home(ROOT / "assets" / "brand" / "swimmer-2026-12" / "share-photo.jpg"), out, quality=86)
    print(out, out.stat().st_size)
