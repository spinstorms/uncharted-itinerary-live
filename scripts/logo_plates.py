"""Which hotel logo files may be shown, and on which plate (data/logo-plates.json says why)."""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
_D = json.loads((ROOT / "data" / "logo-plates.json").read_text(encoding="utf-8"))
NONE, DARK = frozenset(_D["none"]), frozenset(Path(f).stem for f in _D["dark"])


def usable(path: str) -> bool:
    """False for an empty file, a booking site's logo and the like"""
    return path.split("?")[0].lstrip("./") not in NONE


def plate(path: str) -> str:
    """the class for its plate: a pale logo cannot be seen on white"""
    return "pt-logo is-pale" if Path(path.split("?")[0]).stem in DARK and "/hotel-logos" in path else "pt-logo"
