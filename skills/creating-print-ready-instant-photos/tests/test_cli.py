import hashlib
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

from PIL import Image


SKILL_DIR = Path(__file__).resolve().parents[1]
SCRIPT = SKILL_DIR / "scripts" / "instant_photo.py"
PROFILES = SKILL_DIR / "references" / "format-profiles.json"

spec = importlib.util.spec_from_file_location("instant_photo", SCRIPT)
assert spec is not None and spec.loader is not None
instant_photo = importlib.util.module_from_spec(spec)
spec.loader.exec_module(instant_photo)


def run_cli(
    *arguments: str, cwd: Path | None = None
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT), *arguments],
        text=True,
        capture_output=True,
        check=False,
        cwd=cwd,
    )


def make_source(path: Path, size: tuple[int, int] = (600, 800)) -> None:
    image = Image.new("RGB", size, "#ffffff")
    for x in range(size[0]):
        for y in range(size[1]):
            image.putpixel((x, y), (x % 256, y % 256, (x + y) % 256))
    image.save(path)


def test_batch_inspect_continues_after_bad_file_and_writes_versioned_manifest(tmp_path):
    good = tmp_path / "good.jpg"
    Image.new("RGB", (300, 400), "white").save(good)
    bad = tmp_path / "bad.jpg"
    bad.write_text("not an image")
    manifest_path = tmp_path / "manifest.json"

    result = run_cli("inspect", str(good), str(bad), "--output", str(manifest_path))

    assert result.returncode == 1
    manifest = json.loads(manifest_path.read_text())
    assert manifest["version"] == 1
    assert manifest["items"][0]["status"] == "ready"
    assert manifest["items"][0]["normalized_size"] == [300, 400]
    assert manifest["items"][0]["source_sha256"] == hashlib.sha256(good.read_bytes()).hexdigest()
    assert manifest["items"][1]["status"] == "error"
    assert manifest["items"][1]["source_sha256"] == hashlib.sha256(bad.read_bytes()).hexdigest()


def test_prepare_writes_crop_and_outpaint_guide_without_resizing_source(tmp_path):
    source = tmp_path / "source.jpg"
    make_source(source)
    output_dir = tmp_path / "prepared"

    result = run_cli(
        "prepare",
        str(source),
        "--profiles",
        str(PROFILES),
        "--output-dir",
        str(output_dir),
        "--focus",
        "300,400",
        "--protected-box",
        "100,100,500,700",
        "--subject-count",
        "1",
    )

    assert result.returncode == 0, result.stderr
    manifest = json.loads((output_dir / "manifest.json").read_text())
    item = manifest["items"][0]
    assert item["status"] == "ready"
    assert Path(item["crop"]["path"]).is_file()
    guide_path = Path(item["outpaint"]["guide_path"])
    assert guide_path.is_file()
    with Image.open(source) as original, Image.open(guide_path) as guide:
        box = item["outpaint"]["source_box"]
        assert guide.crop(tuple(box)).tobytes() == original.convert("RGB").tobytes()
        assert (box[2] - box[0], box[3] - box[1]) == original.size


def test_render_creates_distinct_default_print_and_preview_names(tmp_path):
    source = tmp_path / "source.jpg"
    make_source(source)
    prepared = tmp_path / "prepared"
    assert run_cli(
        "prepare", str(source), "--profiles", str(PROFILES), "--output-dir", str(prepared),
        "--focus", "300,400", "--subject-count", "1",
    ).returncode == 0

    rendered = tmp_path / "rendered"
    result = run_cli(
        "render", str(prepared / "manifest.json"), "--selection", "conservative", "--output-dir", str(rendered),
    )

    assert result.returncode == 0, result.stderr
    outputs = json.loads(result.stdout)["items"][0]["outputs"]
    print_path = Path(outputs["print"])
    preview_path = Path(outputs["preview"])
    assert print_path.is_file()
    assert preview_path.is_file()
    assert print_path.name != preview_path.name
    assert "-print-300ppi.jpg" in print_path.name
    assert "-preview.jpg" in preview_path.name


def test_render_outpaint_requires_image_and_recomposites_source_rectangle(tmp_path):
    source = tmp_path / "source.jpg"
    make_source(source, (600, 400))
    prepared = tmp_path / "prepared"
    assert run_cli(
        "prepare", str(source), "--profiles", str(PROFILES), "--output-dir", str(prepared),
        "--focus", "300,200", "--subject-count", "1",
    ).returncode == 0
    manifest_path = prepared / "manifest.json"

    missing = run_cli("render", str(manifest_path), "--selection", "outpaint", "--output-dir", str(tmp_path / "missing"))
    assert missing.returncode == 1
    assert "requires --outpaint-image" in missing.stderr

    manifest = json.loads(manifest_path.read_text())
    canvas_size = manifest["items"][0]["outpaint"]["canvas_size"]
    generated = tmp_path / "generated.png"
    Image.new("RGB", tuple(canvas_size), "#0000ff").save(generated)
    rendered = tmp_path / "rendered"
    result = run_cli(
        "render", str(manifest_path), "--selection", "outpaint", "--outpaint-image", str(generated), "--output-dir", str(rendered),
    )

    assert result.returncode == 0, result.stderr
    candidate = Path(json.loads(result.stdout)["items"][0]["candidate"])
    with Image.open(source) as original, Image.open(candidate) as result_image:
        box = manifest["items"][0]["outpaint"]["source_box"]
        assert result_image.crop(tuple(box)).tobytes() == original.convert("RGB").tobytes()


def test_verify_prints_json_errors_and_fails_for_invalid_export(tmp_path):
    source = tmp_path / "source.jpg"
    make_source(source)
    prepared = tmp_path / "prepared"
    assert run_cli(
        "prepare", str(source), "--profiles", str(PROFILES), "--output-dir", str(prepared),
        "--focus", "300,400", "--subject-count", "1",
    ).returncode == 0
    invalid = tmp_path / "invalid-print-300ppi.jpg"
    Image.new("RGB", (10, 10), "white").save(invalid)

    result = run_cli("verify", str(invalid), "--manifest", str(prepared / "manifest.json"))

    assert result.returncode == 1
    payload = json.loads(result.stdout)
    assert payload["errors"] == ["wrong print dimensions", "missing sRGB profile", "wrong print DPI"]


def test_conservative_extension_uses_only_edge_colors_and_restores_source_box():
    source = Image.new("RGB", (4, 2))
    colors = [(255, 0, 0), (0, 255, 0), (0, 0, 255), (255, 255, 0)]
    for x, color in enumerate(colors):
        for y in range(source.height):
            source.putpixel((x, y), color)
    plan = instant_photo.OutpaintPlan(
        canvas_size=(40, 2),
        source_box=instant_photo.Box(18, 0, 22, 2),
        added_fraction=9.0,
    )

    extended = instant_photo.conservative_extension(source, plan)

    assert extended.crop((18, 0, 22, 2)).tobytes() == source.tobytes()
    assert extended.getpixel((8, 0)) == (255, 0, 0)
    assert extended.getpixel((32, 0)) == (255, 255, 0)


def test_prepare_relative_paths_can_render_from_another_working_directory(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    source = project / "input.png"
    make_source(source)
    profiles = project / "profiles.json"
    profiles.write_text(PROFILES.read_text())

    prepared = run_cli(
        "prepare",
        "input.png",
        "--profiles",
        "profiles.json",
        "--output-dir",
        "prepared",
        "--focus",
        "300,400",
        "--subject-count",
        "1",
        cwd=project,
    )

    assert prepared.returncode == 0, prepared.stderr
    manifest_path = project / "prepared" / "manifest.json"
    item = json.loads(manifest_path.read_text())["items"][0]
    assert Path(item["source"]).is_absolute()
    assert Path(item["crop"]["path"]).is_absolute()
    assert Path(item["outpaint"]["guide_path"]).is_absolute()

    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    rendered = run_cli(
        "render",
        str(manifest_path),
        "--selection",
        "conservative",
        "--output-dir",
        str(tmp_path / "rendered"),
        cwd=elsewhere,
    )

    assert rendered.returncode == 0, rendered.stderr
