import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest
from PIL import Image, ImageChops


SKILL_DIR = Path(__file__).resolve().parents[1]
PROFILES = SKILL_DIR / "references" / "format-profiles.json"
SCRIPT = SKILL_DIR / "scripts" / "instant_photo.py"

spec = importlib.util.spec_from_file_location("instant_photo", SCRIPT)
assert spec is not None and spec.loader is not None
instant_photo = importlib.util.module_from_spec(spec)
spec.loader.exec_module(instant_photo)


def run_cli(*arguments: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT), *arguments],
        text=True,
        capture_output=True,
        check=False,
    )


@pytest.mark.parametrize(
    ("profile_id", "expected_size"),
    [
        ("instax-mini", (600, 800)),
        ("instax-square", (800, 800)),
        ("instax-wide", (1260, 840)),
    ],
)
def test_device_image_uses_the_profile_fixed_raster(profile_id, expected_size):
    profile = instant_photo.load_profiles(PROFILES)[profile_id]

    device = instant_photo.make_device_image(
        Image.new("RGB", (460, 620), "#cc4422"), profile
    )

    assert device.mode == "RGB"
    assert device.size == expected_size


def test_device_image_rejects_profiles_without_a_fixed_raster():
    profile = instant_photo.load_profiles(PROFILES)["polaroid-classic"]

    with pytest.raises(ValueError, match="^no fixed device raster profile$"):
        instant_photo.make_device_image(Image.new("RGB", (20, 20)), profile)


def _exact_color_mask(image, color):
    red, green, blue = image.split()
    target_red, target_green, target_blue = color
    match_red = red.point(lambda value: 255 if value == target_red else 0)
    match_green = green.point(lambda value: 255 if value == target_green else 0)
    match_blue = blue.point(lambda value: 255 if value == target_blue else 0)
    return ImageChops.multiply(ImageChops.multiply(match_red, match_green), match_blue)


def test_a4_sheet_has_exact_dpi_safe_photo_bounds_and_external_cut_marks():
    print_front = Image.new("RGB", (638, 1016), "#ff0000")

    sheet = instant_photo.make_print_sheet([print_front], "a4")

    assert sheet.mode == "RGB"
    assert sheet.size == (2480, 3508)
    assert sheet.info["dpi"] == (300, 300)
    photo_box = _exact_color_mask(sheet, (255, 0, 0)).getbbox()
    assert photo_box is not None
    safe_margin = instant_photo.mm_to_px(5)
    assert photo_box[0] >= safe_margin
    assert photo_box[1] >= safe_margin
    assert photo_box[2] <= sheet.width - safe_margin
    assert photo_box[3] <= sheet.height - safe_margin

    cut_marks = _exact_color_mask(sheet, (32, 32, 32))
    assert cut_marks.getbbox() is not None
    assert cut_marks.crop(photo_box).getbbox() is None
    assert cut_marks.getbbox()[0] == photo_box[0] - instant_photo.mm_to_px(3)
    assert cut_marks.getbbox()[1] == photo_box[1] - instant_photo.mm_to_px(3)


def test_sheet_layout_is_deterministic_on_six_by_four_paper():
    fronts = [
        Image.new("RGB", (638, 1016), "#e04444"),
        Image.new("RGB", (638, 1016), "#44aacc"),
    ]

    first = instant_photo.make_print_sheet(fronts, "6x4")
    second = instant_photo.make_print_sheet(fronts, "6x4")

    assert first.size == (1800, 1200)
    assert first.tobytes() == second.tobytes()


def test_generic_back_is_warm_white_texture_without_text_metadata_or_layers():
    profile = instant_photo.load_profiles(PROFILES)["instax-mini"]

    back = instant_photo.make_generic_back(profile)

    assert back.mode == "RGB"
    assert back.size == (638, 1016)
    assert back.getextrema()[0][0] >= 244
    assert back.getextrema()[0][1] <= 250
    assert all(
        key.lower() not in {"comment", "description", "title", "text", "xml"}
        for key in back.info
    )
    assert "A" not in back.getbands()


def test_optional_export_cli_commands_write_the_requested_artifacts(tmp_path):
    source = tmp_path / "source.jpg"
    Image.new("RGB", (460, 620), "#cc4422").save(source)
    device_output = tmp_path / "device.jpg"

    device = run_cli(
        "device", str(source), "--profile", "instax-mini", "--output", str(device_output)
    )

    assert device.returncode == 0, device.stderr
    with Image.open(device_output) as image:
        assert image.size == (600, 800)

    print_front = tmp_path / "front.jpg"
    Image.new("RGB", (638, 1016), "#ff0000").save(print_front)
    sheet_output = tmp_path / "sheet.png"
    sheet = run_cli("sheet", str(print_front), "--paper", "a4", "--output", str(sheet_output))

    assert sheet.returncode == 0, sheet.stderr
    with Image.open(sheet_output) as image:
        assert image.size == (2480, 3508)
        assert all(abs(value - 300) < 1 for value in image.info["dpi"])

    back_output = tmp_path / "back.png"
    back = run_cli("back", "--profile", "instax-mini", "--output", str(back_output))

    assert back.returncode == 0, back.stderr
    with Image.open(back_output) as image:
        assert image.size == (638, 1016)
