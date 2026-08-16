import importlib.util
from dataclasses import FrozenInstanceError
from pathlib import Path

import pytest
from PIL import Image, ImageCms


SKILL_DIR = Path(__file__).resolve().parents[1]
PROFILES = SKILL_DIR / "references" / "format-profiles.json"
SCRIPT = SKILL_DIR / "scripts" / "instant_photo.py"

spec = importlib.util.spec_from_file_location("instant_photo", SCRIPT)
assert spec is not None and spec.loader is not None
instant_photo = importlib.util.module_from_spec(spec)
spec.loader.exec_module(instant_photo)


def test_recomposite_restores_complete_source_rectangle():
    source = Image.new("RGB", (20, 10), "#ff0000")
    generated = Image.new("RGB", (30, 20), "#0000ff")
    box = instant_photo.Box(5, 5, 25, 15)

    merged = instant_photo.recomposite_source(generated, source, box)

    assert merged.crop((5, 5, 25, 15)).tobytes() == source.tobytes()
    assert merged.getpixel((0, 0)) == (0, 0, 255)


def test_subject_adjustment_limits_are_frozen_and_exact():
    limits = instant_photo.SubjectLimits()

    assert limits.max_subject_ev == 0.3
    assert limits.max_local_contrast == 0.08
    assert limits.max_background_desaturation == 0.05
    assert limits.max_edge_ev == 0.2
    with pytest.raises(FrozenInstanceError):
        limits.max_subject_ev = 1.0


def test_subject_adjustments_clamp_every_requested_value():
    image = Image.linear_gradient("L").resize((80, 60)).convert("RGB")
    focal_point = (20, 30)
    limits = instant_photo.SubjectLimits()

    bounded = instant_photo.apply_subject_emphasis(
        image,
        focal_point,
        subject_ev=limits.max_subject_ev,
        local_contrast=limits.max_local_contrast,
        background_desaturation=limits.max_background_desaturation,
        edge_ev=limits.max_edge_ev,
    )
    excessive = instant_photo.apply_subject_emphasis(
        image,
        focal_point,
        subject_ev=3.0,
        local_contrast=0.8,
        background_desaturation=0.5,
        edge_ev=2.0,
    )

    assert excessive.tobytes() == bounded.tobytes()


def test_custom_limits_cannot_relax_the_identity_safety_ceiling():
    image = Image.linear_gradient("L").resize((80, 60)).convert("RGB")
    focal_point = (20, 30)
    safe = instant_photo.apply_subject_emphasis(
        image,
        focal_point,
        subject_ev=0.3,
        local_contrast=0.08,
        background_desaturation=0.05,
        edge_ev=0.2,
    )
    permissive = instant_photo.SubjectLimits(3.0, 0.8, 0.5, 2.0)

    attempted_bypass = instant_photo.apply_subject_emphasis(
        image,
        focal_point,
        subject_ev=3.0,
        local_contrast=0.8,
        background_desaturation=0.5,
        edge_ev=2.0,
        limits=permissive,
    )

    assert attempted_bypass.tobytes() == safe.tobytes()


def test_subject_adjustments_do_not_accept_negative_strengths():
    image = Image.new("RGB", (40, 30), "#808080")

    rendered = instant_photo.apply_subject_emphasis(
        image,
        (20, 15),
        subject_ev=-1.0,
        local_contrast=-1.0,
        background_desaturation=-1.0,
        edge_ev=-1.0,
    )

    assert rendered.tobytes() == image.tobytes()


def test_fresh_film_render_is_deterministic_for_source_bytes():
    source = Image.linear_gradient("L").resize((64, 48)).convert("RGB")

    first = instant_photo.apply_film_style(source, "instax")
    second = instant_photo.apply_film_style(source, "instax")

    assert first.mode == "RGB"
    assert first.tobytes() == second.tobytes()
    assert first.tobytes() != source.tobytes()


def test_compose_paper_uses_exact_profile_geometry_and_quiet_border():
    profile = instant_photo.load_profiles(PROFILES)["instax-mini"]
    photo = Image.new("RGB", (460, 620), "#ff0000")

    paper = instant_photo.compose_paper(photo, profile, dpi=300)

    assert paper.size == (638, 1016)
    image_x = 47
    image_y = 47
    image_width = 543
    image_height = 732
    assert paper.getpixel((image_x + image_width // 2, image_y + image_height // 2)) == (
        255,
        0,
        0,
    )
    assert paper.getpixel((image_x - 1, image_y)) != (255, 0, 0)
    for point in ((0, 0), (637, 0), (0, 1015), (637, 1015)):
        pixel = paper.getpixel(point)
        assert pixel[0] == pixel[1] == pixel[2]
        assert 244 <= pixel[0] <= 250


def test_mini_print_has_exact_pixels_rgb_dpi_and_srgb_profile(tmp_path):
    profile = instant_photo.load_profiles(PROFILES)["instax-mini"]
    photo = Image.new("RGB", (460, 620), "#808080")
    output = tmp_path / "mini-print-300ppi.jpg"

    instant_photo.save_print(photo, profile, output)

    with Image.open(output) as rendered:
        assert rendered.size == (638, 1016)
        assert rendered.mode == "RGB"
        assert all(abs(value - 300) < 1 for value in rendered.info["dpi"])
        assert rendered.info["icc_profile"]


def test_phone_preview_is_rgb_with_a_1600_pixel_long_edge(tmp_path):
    print_image = Image.new("RGB", (638, 1016), "#f7f7f7")
    output = tmp_path / "mini-preview.jpg"

    instant_photo.save_preview(print_image, output)

    with Image.open(output) as preview:
        assert preview.mode == "RGB"
        assert max(preview.size) == 1600
        corner = preview.getpixel((0, 0))
        assert max(corner) - min(corner) <= 2


def test_verify_export_accepts_valid_print_and_preview(tmp_path):
    profile = instant_photo.load_profiles(PROFILES)["instax-mini"]
    photo = Image.new("RGB", (460, 620), "#808080")
    print_output = tmp_path / "portrait-instax-mini-portrait-print-300ppi.jpg"
    preview_output = tmp_path / "portrait-instax-mini-portrait-preview.jpg"
    instant_photo.save_print(photo, profile, print_output)
    instant_photo.save_preview(Image.open(print_output), preview_output)

    assert instant_photo.verify_export(print_output, profile, "print") == []
    assert instant_photo.verify_export(preview_output, profile, "preview") == []


def test_verify_export_reports_stable_dimension_and_filename_errors(tmp_path):
    profile = instant_photo.load_profiles(PROFILES)["instax-mini"]
    srgb = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()
    wrong_size = tmp_path / "portrait-print-300ppi.jpg"
    Image.new("RGB", (100, 100), "white").save(
        wrong_size, dpi=(300, 300), icc_profile=srgb
    )
    wrong_name = tmp_path / "portrait.jpg"
    instant_photo.save_print(Image.new("RGB", (460, 620)), profile, wrong_name)

    assert instant_photo.verify_export(wrong_size, profile, "print") == [
        "wrong print dimensions"
    ]
    assert instant_photo.verify_export(wrong_name, profile, "print") == [
        "print filename missing print-300ppi marker"
    ]


def test_verify_export_rejects_a_non_srgb_icc_profile(tmp_path):
    profile = instant_photo.load_profiles(PROFILES)["instax-mini"]
    lab_profile = ImageCms.ImageCmsProfile(ImageCms.createProfile("LAB")).tobytes()
    output = tmp_path / "portrait-print-300ppi.jpg"
    Image.new("RGB", (638, 1016), "white").save(
        output, dpi=(300, 300), icc_profile=lab_profile
    )

    assert instant_photo.verify_export(output, profile, "print") == [
        "output profile must be sRGB"
    ]


def test_verify_export_rejects_rgba_and_alpha_explicitly(tmp_path):
    profile = instant_photo.load_profiles(PROFILES)["instax-mini"]
    srgb = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()
    output = tmp_path / "portrait-print-300ppi.png"
    Image.new("RGBA", (638, 1016), (255, 255, 255, 128)).save(
        output, dpi=(300, 300), icc_profile=srgb
    )

    assert instant_photo.verify_export(output, profile, "print") == [
        "output must be RGB",
        "output must not contain alpha",
    ]


def test_verify_export_requires_preview_filename_marker(tmp_path):
    profile = instant_photo.load_profiles(PROFILES)["instax-mini"]
    output = tmp_path / "portrait.jpg"
    Image.new("RGB", (1200, 1600), "#dddddd").save(output)

    assert instant_photo.verify_export(output, profile, "preview") == [
        "preview filename missing preview marker"
    ]
