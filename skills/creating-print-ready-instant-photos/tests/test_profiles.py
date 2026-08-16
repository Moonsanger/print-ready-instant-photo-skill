import importlib.util
from pathlib import Path


SKILL_DIR = Path(__file__).resolve().parents[1]
PROFILES = SKILL_DIR / "references" / "format-profiles.json"
SCRIPT = SKILL_DIR / "scripts" / "instant_photo.py"

spec = importlib.util.spec_from_file_location("instant_photo", SCRIPT)
assert spec is not None and spec.loader is not None
instant_photo = importlib.util.module_from_spec(spec)
spec.loader.exec_module(instant_photo)


def test_loads_all_five_profiles():
    profiles = instant_photo.load_profiles(PROFILES)
    assert set(profiles) == {
        "instax-mini",
        "instax-square",
        "instax-wide",
        "polaroid-classic",
        "polaroid-go",
    }


def test_instax_mini_is_638_by_1016_pixels_at_300_ppi():
    profile = instant_photo.load_profiles(PROFILES)["instax-mini"]
    assert instant_photo.physical_pixels(profile) == (638, 1016)


def test_mm_to_px_rounds_consistently():
    assert instant_photo.mm_to_px(54) == 638
    assert instant_photo.mm_to_px(86) == 1016
