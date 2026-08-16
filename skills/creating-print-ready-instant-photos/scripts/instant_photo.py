"""Instant photo helpers."""

import json
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path


def mm_to_px(mm: float, dpi: int = 300) -> int:
    pixels = Decimal(str(mm)) * Decimal(dpi) / Decimal("25.4")
    return int(pixels.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def load_profiles(path: Path) -> dict[str, dict]:
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def physical_pixels(profile: dict, dpi: int = 300) -> tuple[int, int]:
    width_mm, height_mm = profile["outer_mm"]
    return mm_to_px(width_mm, dpi), mm_to_px(height_mm, dpi)
