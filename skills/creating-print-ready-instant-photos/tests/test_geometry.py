import importlib.util
from pathlib import Path


SKILL_DIR = Path(__file__).resolve().parents[1]
PROFILES = SKILL_DIR / "references" / "format-profiles.json"
SCRIPT = SKILL_DIR / "scripts" / "instant_photo.py"

spec = importlib.util.spec_from_file_location("instant_photo", SCRIPT)
assert spec is not None and spec.loader is not None
instant_photo = importlib.util.module_from_spec(spec)
spec.loader.exec_module(instant_photo)


def test_crop_rejects_more_than_ten_percent():
    assert instant_photo.build_crop_candidate((1000, 1000), 0.70, (500, 500), []) is None


def test_crop_rejects_protected_box_intersection():
    protected = [instant_photo.Box(0, 0, 180, 1000)]
    assert (
        instant_photo.build_crop_candidate((1000, 1000), 0.90, (500, 500), protected)
        is None
    )


def test_crop_at_ten_percent_keeps_the_focal_point_and_protected_box():
    protected = [instant_photo.Box(0, 0, 100, 1000)]
    crop = instant_photo.build_crop_candidate(
        (1000, 1000), 0.90, (50, 500), protected
    )
    assert crop is not None
    assert crop.box == instant_photo.Box(0, 0, 900, 1000)
    assert crop.removed_fraction == 0.10
    assert crop.box.contains(protected[0])


def test_outpaint_preserves_complete_source_rectangle():
    plan = instant_photo.build_outpaint_plan((1200, 800), 1.0, (600, 400))
    assert plan.canvas_size == (1200, 1200)
    assert (plan.source_box.width, plan.source_box.height) == (1200, 800)


def test_outpaint_centers_source_and_measures_added_area():
    plan = instant_photo.build_outpaint_plan((1200, 800), 1.0, (600, 400))
    assert plan.source_box == instant_photo.Box(0, 200, 1200, 1000)
    assert plan.added_fraction == 0.50


def test_landscape_group_prefers_wide():
    profiles = instant_photo.load_profiles(PROFILES)
    chosen = instant_photo.choose_profile(
        (1600, 900), profiles, subject_count=4, min_source_ppi=300
    )
    assert chosen.profile_id == "instax-wide"


def test_go_only_beats_classic_when_classic_lacks_required_ppi():
    profiles = instant_photo.load_profiles(PROFILES)
    polaroid_profiles = {
        profile_id: profiles[profile_id]
        for profile_id in ("polaroid-classic", "polaroid-go")
    }
    chosen = instant_photo.choose_profile(
        (560, 550), polaroid_profiles, subject_count=1, min_source_ppi=300
    )
    assert chosen.profile_id == "polaroid-go"
