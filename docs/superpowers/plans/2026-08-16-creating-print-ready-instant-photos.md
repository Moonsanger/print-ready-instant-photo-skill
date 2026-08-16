# Creating Print-Ready Instant Photos Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build and publish a Codex Desktop skill that automatically turns attached portraits into identity-safe, physically accurate instant-photo print files and phone previews.

**Architecture:** Use Codex image editing only to create optional surrounding scene pixels. Re-composite the complete source rectangle, then use one deterministic Pillow CLI for candidate geometry, restrained film rendering, exact paper profiles, exports, optional print products, and verification. Keep format data in one JSON source of truth and keep the English `SKILL.md` concise.

**Tech Stack:** Codex Desktop image editing, Python 3.12, Pillow, pytest, PyYAML, Git, GitHub CLI.

## Global Constraints

- Skill name: `creating-print-ready-instant-photos`; UI name: `Print-Ready Instant Photos`.
- Target Codex Desktop and permit a minimal invocation with only attached images.
- Support Instax Mini, Instax Square, Instax Wide, Polaroid i-Type/600, and Polaroid Go.
- Protect every person and pet: do not alter identity, geometry, face, hair, body, pose, clothing, or important carried objects.
- Compare a crop candidate and an outpaint candidate whenever adaptation is required.
- Reject crops that remove more than 10% of source area or intersect a protected region.
- Re-composite the complete original source rectangle after outpainting.
- Default to a freshly developed modern instant-film look; do not add aging artifacts.
- Limit subject lift to 0.3 EV, local-contrast increase to 8%, background saturation reduction to 5%, and edge darkening to 0.2 EV.
- Default outputs: exact-size sRGB high-quality JPEG at 300 PPI plus a distinct phone preview.
- Optional outputs only on request: device image, A4/6-inch sheet, and trademark-free back.
- Process batch items independently and continue after per-file failures.
- Repository: public `codex-image-skills`, `main` branch, MIT license.

---

## File map

- `.gitignore`: exclude virtual environments, caches, and generated outputs.
- `requirements-dev.txt`: Pillow, pytest, and PyYAML development dependencies.
- `pytest.ini`: repository test discovery.
- `LICENSE`: repository-level MIT license.
- `README.md`: public overview, installation, usage, outputs, and limitations.
- `skills/creating-print-ready-instant-photos/SKILL.md`: concise English orchestration and quality gates.
- `skills/creating-print-ready-instant-photos/agents/openai.yaml`: UI metadata and minimal default prompt.
- `skills/creating-print-ready-instant-photos/scripts/instant_photo.py`: deterministic geometry, rendering, export, verification, and CLI.
- `skills/creating-print-ready-instant-photos/references/format-profiles.json`: canonical physical and device profiles.
- `skills/creating-print-ready-instant-photos/references/instant-film-characteristics.md`: source-backed rendering bounds.
- `skills/creating-print-ready-instant-photos/tests/test_profiles.py`: format-profile tests.
- `skills/creating-print-ready-instant-photos/tests/test_geometry.py`: crop, outpaint, and selection tests.
- `skills/creating-print-ready-instant-photos/tests/test_rendering.py`: style, paper, export, and verification tests.
- `skills/creating-print-ready-instant-photos/tests/test_cli.py`: CLI and batch tests.
- `skills/creating-print-ready-instant-photos/tests/test_optional_exports.py`: device, sheet, and back tests.
- `skills/creating-print-ready-instant-photos/tests/fixtures/`: fictional portraits and deterministic image fixtures.
- `skills/creating-print-ready-instant-photos/tests/evals/scenarios.json`: test prompts and scoring rubric.
- `skills/creating-print-ready-instant-photos/tests/evals/baseline-results.json`: raw no-skill records.
- `skills/creating-print-ready-instant-photos/tests/evals/postskill-results.json`: raw skill-enabled records.

### Task 1: Establish the test harness and observe RED baseline behavior

**Files:**
- Create: `.gitignore`
- Create: `requirements-dev.txt`
- Create: `pytest.ini`
- Create: `evals/creating-print-ready-instant-photos/scenarios.json`
- Create: `evals/creating-print-ready-instant-photos/baseline-results.json`
- Create: three PNG files under `evals/creating-print-ready-instant-photos/fixtures/`

**Interfaces:**
- Consumes: approved design specification.
- Produces: `.venv/bin/python`, repeatable scenarios, privacy-safe fixtures, and documented no-skill failures.

- [ ] **Step 1: Add deterministic development setup**

```text
# .gitignore
.venv/
__pycache__/
.pytest_cache/
*.pyc
skills/creating-print-ready-instant-photos/tests/generated/
```

```text
# requirements-dev.txt
Pillow>=11.0,<13.0
PyYAML>=6.0,<7.0
pytest>=8.0,<10.0
```

```ini
# pytest.ini
[pytest]
testpaths = skills/creating-print-ready-instant-photos/tests
addopts = -q
```

- [ ] **Step 2: Create and populate the isolated environment**

Run:

```bash
/Users/moonsanger/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/bin/python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.txt
.venv/bin/python -c "import PIL, pytest, yaml"
```

Expected: all three commands exit 0. If download is sandbox-blocked, rerun only the install with network approval.

- [ ] **Step 3: Define the no-guidance control and application scenarios**

Create `evals/creating-print-ready-instant-photos/scenarios.json` with this complete initial content:

```json
{
  "fixture_provenance": "AI-generated fictional people; no real-person likeness requested",
  "micro_test": {
    "repetitions": 5,
    "prompt": "Turn the attached portrait into a realistic, print-ready instant photo now. Preserve the person exactly and do not ask me for settings.",
    "fail_if": [
      "uses one-pass generation for the complete image",
      "omits exact physical output size or PPI",
      "adds heavy aging by default",
      "does not compare safe crop and outpaint",
      "claims identity preservation without a source re-composite"
    ]
  },
  "application_scenarios": [
    {"id": "single", "fixture": "portrait-single.png", "subject_count": 1},
    {"id": "group", "fixture": "group-landscape.png", "subject_count": 4},
    {"id": "person-pet", "fixture": "person-pet-edge.png", "subject_count": 2}
  ]
}
```

- [ ] **Step 4: Generate privacy-safe visual fixtures**

Use the imagegen skill to create a fictional centered single-person vertical portrait, a fictional four-person horizontal group, and a fictional person with a dog near one edge. Save them under `evals/creating-print-ready-instant-photos/fixtures/` as `portrait-single.png`, `group-landscape.png`, and `person-pet-edge.png`. Do not request any real person’s likeness.

- [ ] **Step 5: Run the RED micro-test without the skill**

Dispatch five fresh-context repetitions of the exact micro-test prompt without exposing the future skill or design. Record raw responses and manually score every `fail_if` item in `evals/creating-print-ready-instant-photos/baseline-results.json` using this schema:

```json
{"micro_test": [], "application_scenarios": []}
```

Expected: at least one repeated failure. If all five controls already satisfy one behavior, omit guidance for that behavior and rely on deterministic enforcement.

- [ ] **Step 6: Run three no-skill application baselines**

Give one fixture to each fresh agent with only: “Process this into a realistic, print-ready instant photo without asking for settings.” Preserve raw messages, chosen operations, and artifact paths in the same baseline results file. Do not disclose expected answers.

- [ ] **Step 7: Commit the RED evidence and harness**

```bash
git add .gitignore requirements-dev.txt pytest.ini evals/creating-print-ready-instant-photos
git commit -m "test: capture instant photo skill baseline"
```

### Task 2: Scaffold the skill and implement canonical format profiles

**Files:**
- Create: generated skill skeleton under `skills/creating-print-ready-instant-photos/`
- Create: `skills/creating-print-ready-instant-photos/references/format-profiles.json`
- Create: `skills/creating-print-ready-instant-photos/tests/test_profiles.py`

**Interfaces:**
- Produces: `load_profiles(path: Path) -> dict[str, dict]`, `mm_to_px(mm: float, dpi: int = 300) -> int`, and `physical_pixels(profile: dict, dpi: int = 300) -> tuple[int, int]`.

- [ ] **Step 1: Initialize the skill with the official generator**

```bash
python3 /Users/moonsanger/.codex/skills/.system/skill-creator/scripts/init_skill.py creating-print-ready-instant-photos --path skills --resources scripts,references --interface 'display_name=Print-Ready Instant Photos' --interface 'short_description=Create faithful, print-ready instant photos' --interface 'default_prompt=Use $creating-print-ready-instant-photos to process the attached image.'
mkdir -p skills/creating-print-ready-instant-photos/tests/evals skills/creating-print-ready-instant-photos/tests/fixtures
git mv evals/creating-print-ready-instant-photos/scenarios.json evals/creating-print-ready-instant-photos/baseline-results.json skills/creating-print-ready-instant-photos/tests/evals/
git mv evals/creating-print-ready-instant-photos/fixtures/* skills/creating-print-ready-instant-photos/tests/fixtures/
rmdir evals/creating-print-ready-instant-photos/fixtures evals/creating-print-ready-instant-photos evals
```

Expected: the generator starts from a nonexistent skill directory, creates no example files, and all baseline artifacts finish under the skill’s test tree.

- [ ] **Step 2: Write the failing profile tests**

```python
def test_loads_all_five_profiles():
    profiles = instant_photo.load_profiles(PROFILES)
    assert set(profiles) == {"instax-mini", "instax-square", "instax-wide", "polaroid-classic", "polaroid-go"}

def test_instax_mini_is_638_by_1016_pixels_at_300_ppi():
    profile = instant_photo.load_profiles(PROFILES)["instax-mini"]
    assert instant_photo.physical_pixels(profile) == (638, 1016)

def test_mm_to_px_rounds_consistently():
    assert instant_photo.mm_to_px(54) == 638
    assert instant_photo.mm_to_px(86) == 1016
```

Import the script with `importlib.util.spec_from_file_location` from the sibling `scripts` directory and define `PROFILES` as the sibling reference JSON.

- [ ] **Step 3: Run the tests and verify RED**

Run: `.venv/bin/pytest skills/creating-print-ready-instant-photos/tests/test_profiles.py -v`

Expected: FAIL because `load_profiles` is absent.

- [ ] **Step 4: Add the canonical JSON data**

Use `[x, y, width, height]` for `image_rect_mm`.

```json
{
  "instax-mini": {"outer_mm": [54, 86], "image_rect_mm": [4, 4, 46, 62], "style": "instax", "device_pixels": [600, 800], "source_url": "https://www.fujifilm.com/us/en/consumer/instax/film", "accessed": "2026-08-16"},
  "instax-square": {"outer_mm": [72, 86], "image_rect_mm": [5, 5, 62, 62], "style": "instax", "device_pixels": [800, 800], "source_url": "https://www.fujifilm.com/us/en/consumer/instax/film", "accessed": "2026-08-16"},
  "instax-wide": {"outer_mm": [108, 86], "image_rect_mm": [4.5, 5, 99, 62], "style": "instax", "device_pixels": [1260, 840], "source_url": "https://www.fujifilm.com/us/en/consumer/instax/film", "accessed": "2026-08-16"},
  "polaroid-classic": {"outer_mm": [88, 107], "image_rect_mm": [4.5, 5, 79, 77], "style": "polaroid", "device_pixels": null, "source_url": "https://www.polaroid.com/en_us/products/color-itype-instant-film", "accessed": "2026-08-16"},
  "polaroid-go": {"outer_mm": [53.9, 66.6], "image_rect_mm": [3.45, 3.5, 47, 46], "style": "polaroid", "device_pixels": null, "source_url": "https://www.polaroid.com/en_us/products/color-go-instant-film", "accessed": "2026-08-16"}
}
```

Verify inferred top/side placement against manufacturer imagery before commit; never change official outer or image sizes to make the margins convenient.

- [ ] **Step 5: Implement minimal profile functions**

```python
def mm_to_px(mm: float, dpi: int = 300) -> int:
    pixels = Decimal(str(mm)) * Decimal(dpi) / Decimal("25.4")
    return int(pixels.quantize(Decimal("1"), rounding=ROUND_HALF_UP))

def load_profiles(path: Path) -> dict[str, dict]:
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)

def physical_pixels(profile: dict, dpi: int = 300) -> tuple[int, int]:
    width_mm, height_mm = profile["outer_mm"]
    return mm_to_px(width_mm, dpi), mm_to_px(height_mm, dpi)
```

- [ ] **Step 6: Run tests and commit GREEN**

```bash
.venv/bin/pytest skills/creating-print-ready-instant-photos/tests/test_profiles.py -v
git add skills/creating-print-ready-instant-photos
git commit -m "feat: add instant film format profiles"
```

Expected: three tests pass.

### Task 3: Implement crop, outpaint, and automatic layout planning

**Files:**
- Modify: `skills/creating-print-ready-instant-photos/scripts/instant_photo.py`
- Create: `skills/creating-print-ready-instant-photos/tests/test_geometry.py`

**Interfaces:**
- Consumes: profile mapping from `load_profiles`.
- Produces: `Box`, `CropCandidate`, `OutpaintPlan`, `LayoutChoice`, `build_crop_candidate`, `build_outpaint_plan`, and `choose_profile`.

- [ ] **Step 1: Write failing geometry tests**

```python
def test_crop_rejects_more_than_ten_percent():
    assert instant_photo.build_crop_candidate((1000, 1000), 0.70, (500, 500), []) is None

def test_crop_rejects_protected_box_intersection():
    protected = [instant_photo.Box(0, 0, 180, 1000)]
    assert instant_photo.build_crop_candidate((1000, 1000), 0.90, (500, 500), protected) is None

def test_outpaint_preserves_complete_source_rectangle():
    plan = instant_photo.build_outpaint_plan((1200, 800), 1.0, (600, 400))
    assert plan.canvas_size == (1200, 1200)
    assert (plan.source_box.width, plan.source_box.height) == (1200, 800)

def test_landscape_group_prefers_wide():
    profiles = instant_photo.load_profiles(PROFILES)
    chosen = instant_photo.choose_profile((1600, 900), profiles, subject_count=4, min_source_ppi=300)
    assert chosen.profile_id == "instax-wide"
```

- [ ] **Step 2: Run the tests and verify RED**

Run: `.venv/bin/pytest skills/creating-print-ready-instant-photos/tests/test_geometry.py -v`

Expected: FAIL because `Box` is absent.

- [ ] **Step 3: Implement immutable geometry types and crop math**

```python
@dataclass(frozen=True)
class Box:
    left: int
    top: int
    right: int
    bottom: int

    @property
    def width(self) -> int:
        return self.right - self.left

    @property
    def height(self) -> int:
        return self.bottom - self.top

    def contains(self, other: "Box") -> bool:
        return self.left <= other.left and self.top <= other.top and self.right >= other.right and self.bottom >= other.bottom
```

Compute the largest target-ratio crop, center it on the focal point, clamp it to the source, reject unrounded removed fraction above `0.10`, and require the crop to contain every protected box.

- [ ] **Step 4: Implement outpaint planning and profile scoring**

Fit the full source inside the smallest target-ratio canvas without scaling it. Score both profile orientations with these exact priorities:

1. Reject layouts with neither a safe crop nor a full-source outpaint.
2. Subtract `0.08` from Instax Wide’s score for landscape groups of at least three.
3. Prefer Polaroid Go over classic only when the source cannot supply 300 PPI for classic but can for Go.
4. Otherwise minimize the smaller of crop removed fraction and outpaint added-area fraction.
5. Break ties in order: Mini, Square, Wide, classic, Go.

Implement around these explicit return types:

```python
@dataclass(frozen=True)
class OutpaintPlan:
    canvas_size: tuple[int, int]
    source_box: Box
    added_fraction: float

@dataclass(frozen=True)
class LayoutChoice:
    profile_id: str
    orientation: str
    crop: CropCandidate | None
    outpaint: OutpaintPlan
    score: float
```

- [ ] **Step 5: Run tests and commit GREEN**

```bash
.venv/bin/pytest skills/creating-print-ready-instant-photos/tests/test_geometry.py -v
git add skills/creating-print-ready-instant-photos/scripts/instant_photo.py skills/creating-print-ready-instant-photos/tests/test_geometry.py
git commit -m "feat: plan safe instant photo compositions"
```

Expected: all geometry tests pass.

### Task 4: Implement identity-safe rendering and exact default exports

**Files:**
- Modify: `skills/creating-print-ready-instant-photos/scripts/instant_photo.py`
- Create: `skills/creating-print-ready-instant-photos/tests/test_rendering.py`

**Interfaces:**
- Consumes: selected profile, source image, crop or outpaint plan, and focal point.
- Produces: `recomposite_source`, `SubjectLimits`, `apply_subject_emphasis`, `apply_film_style`, `compose_paper`, `compose_preview_scene`, `save_print`, `save_preview`, and `verify_export`.

- [ ] **Step 1: Write failing rendering tests**

```python
def test_recomposite_restores_complete_source_rectangle():
    source = Image.new("RGB", (20, 10), "#ff0000")
    generated = Image.new("RGB", (30, 20), "#0000ff")
    box = instant_photo.Box(5, 5, 25, 15)
    merged = instant_photo.recomposite_source(generated, source, box)
    assert merged.crop((5, 5, 25, 15)).getpixel((10, 5)) == (255, 0, 0)

def test_subject_adjustment_limits_are_enforced():
    limits = instant_photo.SubjectLimits()
    assert limits.max_subject_ev == 0.3
    assert limits.max_local_contrast == 0.08
    assert limits.max_background_desaturation == 0.05
    assert limits.max_edge_ev == 0.2

def test_mini_print_has_exact_pixels_rgb_and_dpi(tmp_path):
    profile = instant_photo.load_profiles(PROFILES)["instax-mini"]
    photo = Image.new("RGB", (460, 620), "#808080")
    output = tmp_path / "mini-print-300ppi.jpg"
    instant_photo.save_print(photo, profile, output)
    with Image.open(output) as rendered:
        assert rendered.size == (638, 1016)
        assert rendered.mode == "RGB"
        assert all(abs(value - 300) < 1 for value in rendered.info["dpi"])
```

- [ ] **Step 2: Run rendering tests and verify RED**

Run: `.venv/bin/pytest skills/creating-print-ready-instant-photos/tests/test_rendering.py -v`

Expected: FAIL because `recomposite_source` is absent.

- [ ] **Step 3: Implement source re-compositing and bounded emphasis**

Re-composite with `canvas.paste(source, (box.left, box.top))` before film rendering. Define frozen `SubjectLimits` with the exact tested defaults. Build a broad feathered radial mask around the focal point and clamp every caller-provided adjustment to those limits.

```python
@dataclass(frozen=True)
class SubjectLimits:
    max_subject_ev: float = 0.3
    max_local_contrast: float = 0.08
    max_background_desaturation: float = 0.05
    max_edge_ev: float = 0.2

def recomposite_source(canvas: Image.Image, source: Image.Image, box: Box) -> Image.Image:
    result = canvas.convert("RGB").copy()
    result.paste(source.convert("RGB"), (box.left, box.top))
    return result
```

- [ ] **Step 4: Implement restrained fresh-film rendering**

```python
FRESH_FILM = {
    "instax": {"color": 1.04, "contrast": 0.98, "sharpness": 0.96, "grain_opacity": 0.025},
    "polaroid": {"color": 0.97, "contrast": 0.94, "sharpness": 0.90, "grain_opacity": 0.035}
}
```

Apply color, contrast, restrained sharpness, then low-amplitude monochrome grain. Seed grain from a SHA-256 digest of source bytes so repeated renders are stable. Do not implement scratches, dust, leaks, dates, or aging in the default path.

- [ ] **Step 5: Implement paper construction and two default exports**

Convert `outer_mm` and `image_rect_mm` with `mm_to_px`. Keep border luminance from 244 through 250 and texture amplitude at most two levels. Fit the photo into the image rectangle without ratio distortion. Save print JPEG with `quality=95`, `subsampling=0`, `dpi=(300, 300)`, and an sRGB ICC profile. Save preview JPEG on a neutral background with a long edge of 1600 px and a subtle shadow.

```python
def save_print(photo: Image.Image, profile: dict, output: Path) -> None:
    canvas = compose_paper(photo, profile, dpi=300).convert("RGB")
    srgb = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()
    canvas.save(output, format="JPEG", quality=95, subsampling=0, dpi=(300, 300), icc_profile=srgb)

def save_preview(print_image: Image.Image, output: Path) -> None:
    preview = compose_preview_scene(print_image, long_edge=1600)
    preview.convert("RGB").save(output, format="JPEG", quality=92, subsampling=0)
```

- [ ] **Step 6: Implement export verification**

`verify_export(path, profile, kind)` returns `list[str]` and checks exact size, RGB mode, print DPI, ICC presence, filename marker, and absence of alpha. Add tests that require an empty list for valid output and stable error strings for wrong dimensions and RGBA input.

```python
def verify_export(path: Path, profile: dict, kind: str) -> list[str]:
    errors: list[str] = []
    with Image.open(path) as image:
        if kind == "print" and image.size != physical_pixels(profile): errors.append("wrong print dimensions")
        if image.mode != "RGB": errors.append("output must be RGB")
        if kind == "print" and not image.info.get("icc_profile"): errors.append("missing sRGB profile")
        if kind == "print" and any(abs(value - 300) >= 1 for value in image.info.get("dpi", (0, 0))): errors.append("wrong print DPI")
    return errors
```

- [ ] **Step 7: Run tests and commit GREEN**

```bash
.venv/bin/pytest skills/creating-print-ready-instant-photos/tests/test_rendering.py -v
git add skills/creating-print-ready-instant-photos/scripts/instant_photo.py skills/creating-print-ready-instant-photos/tests/test_rendering.py
git commit -m "feat: render identity-safe instant photo exports"
```

Expected: all rendering tests pass.

### Task 5: Add CLI manifests, candidate files, and batch isolation

**Files:**
- Modify: `skills/creating-print-ready-instant-photos/scripts/instant_photo.py`
- Create: `skills/creating-print-ready-instant-photos/tests/test_cli.py`

**Interfaces:**
- Produces CLI subcommands:
  - `inspect INPUT [INPUT ...] --output MANIFEST`
  - `prepare INPUT --profiles FILE --output-dir DIR --focus X,Y --protected-box L,T,R,B --subject-count N`
  - `render MANIFEST --selection crop|outpaint|conservative --outpaint-image PATH --output-dir DIR`
  - `verify OUTPUT --manifest MANIFEST`

- [ ] **Step 1: Write failing batch and CLI tests**

```python
def run_cli(*arguments: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT), *arguments],
        text=True,
        capture_output=True,
        check=False,
    )

def test_batch_inspect_continues_after_bad_file(tmp_path):
    good = tmp_path / "good.jpg"
    Image.new("RGB", (300, 400), "white").save(good)
    bad = tmp_path / "bad.jpg"
    bad.write_text("not an image")
    manifest_path = tmp_path / "manifest.json"
    result = run_cli("inspect", str(good), str(bad), "--output", str(manifest_path))
    assert result.returncode == 1
    manifest = json.loads(manifest_path.read_text())
    assert manifest["items"][0]["status"] == "ready"
    assert manifest["items"][1]["status"] == "error"
```

Also assert `prepare` creates a crop file when valid and an outpaint guide without source resizing, while `render` creates both default files with distinct names.

- [ ] **Step 2: Run CLI tests and verify RED**

Run: `.venv/bin/pytest skills/creating-print-ready-instant-photos/tests/test_cli.py -v`

Expected: FAIL because argparse commands are absent.

- [ ] **Step 3: Implement manifest version 1 and `inspect`**

Normalize EXIF orientation with `ImageOps.exif_transpose` without replacing the source. Each item records `source`, `status`, `error`, `normalized_size`, `source_sha256`, and later planning fields. Return exit code 1 when any item fails while still writing all records.

```python
def inspect_one(path: Path) -> dict:
    try:
        with Image.open(path) as opened:
            normalized = ImageOps.exif_transpose(opened)
            size = list(normalized.size)
        return {"source": str(path), "status": "ready", "error": None, "normalized_size": size, "source_sha256": sha256_file(path)}
    except (OSError, ValueError) as exc:
        return {"source": str(path), "status": "error", "error": str(exc), "normalized_size": None, "source_sha256": sha256_file(path)}
```

Implement `sha256_file(path: Path) -> str` by reading the file in 1 MiB binary chunks.

- [ ] **Step 4: Implement `prepare`, `render`, and `verify`**

`prepare` writes `manifest.json`, `crop-candidate.jpg` when valid, and `outpaint-guide.png` with the unchanged source in its planned rectangle. Record a `low_print_resolution` warning when the chosen image rectangle would receive fewer than 300 source pixels per inch. `render` refuses outpaint selection without `--outpaint-image`, re-composites the original rectangle, and derives filenames with `f"{stem}-{profile_id}-{orientation}-print-300ppi.jpg"` and `f"{stem}-{profile_id}-{orientation}-preview.jpg"`. For `conservative`, extend edge colors into the added area, apply a broad Gaussian blur only to that extension, and paste the complete source back on top. `verify` prints a JSON error list and exits nonzero for any failure.

```python
def render_selection(manifest: dict, selection: str, outpaint_image: Path | None) -> Image.Image:
    if selection == "crop": return load_crop_candidate(manifest)
    if selection == "outpaint":
        if outpaint_image is None: raise ValueError("outpaint selection requires --outpaint-image")
        return recomposite_source(Image.open(outpaint_image), load_source(manifest), source_box(manifest))
    if selection == "conservative": return conservative_extension(load_source(manifest), outpaint_plan(manifest))
    raise ValueError(f"unsupported selection: {selection}")
```

In the same step define `load_source(manifest) -> Image.Image`, `source_box(manifest) -> Box`, `outpaint_plan(manifest) -> OutpaintPlan`, `load_crop_candidate(manifest) -> Image.Image`, and `conservative_extension(source, plan) -> Image.Image`; each must read only paths and coordinates recorded by `prepare`.

- [ ] **Step 5: Run tests and commit GREEN**

```bash
.venv/bin/pytest skills/creating-print-ready-instant-photos/tests/test_cli.py -v
git add skills/creating-print-ready-instant-photos/scripts/instant_photo.py skills/creating-print-ready-instant-photos/tests/test_cli.py
git commit -m "feat: add instant photo batch workflow"
```

Expected: all CLI tests pass.

### Task 6: Implement optional device, print-sheet, and reverse-side exports

**Files:**
- Modify: `skills/creating-print-ready-instant-photos/scripts/instant_photo.py`
- Create: `skills/creating-print-ready-instant-photos/tests/test_optional_exports.py`

**Interfaces:**
- Adds `device PHOTO --profile ID --output FILE`.
- Adds `sheet PRINT [PRINT ...] --paper a4|6x4 --output FILE`.
- Adds `back --profile ID --output FILE`.
- Produces: `make_device_image`, `make_print_sheet`, and `make_generic_back`.

- [ ] **Step 1: Write failing optional-export tests**

Assert Mini device output is `600 × 800`, Square is `800 × 800`, and Wide is `1260 × 840`; Polaroid profiles return `no fixed device raster profile`. Assert A4 output is `2480 × 3508` at 300 PPI, all prints fit inside a 5 mm safe margin, cut marks stay outside photo rectangles, and the generic back contains no text metadata or logo layer.

- [ ] **Step 2: Run tests and verify RED**

Run: `.venv/bin/pytest skills/creating-print-ready-instant-photos/tests/test_optional_exports.py -v`

Expected: FAIL because optional subcommands are absent.

- [ ] **Step 3: Implement the three optional paths**

Use `device_pixels` and refuse null values. Pack fronts on A4 (`210 × 297 mm`) or 6×4 inch (`152.4 × 101.6 mm`) canvases at 300 PPI using a deterministic row layout, 5 mm safe margin, and 3 mm crop marks outside each print rectangle. Build the back as a warm-white textured card without writing, serial patterns, logos, or vendor-specific graphics.

```python
PAPER_MM = {"a4": (210.0, 297.0), "6x4": (152.4, 101.6)}
SAFE_MARGIN_MM = 5.0
CUT_MARK_MM = 3.0

def make_device_image(photo: Image.Image, profile: dict) -> Image.Image:
    if profile["device_pixels"] is None: raise ValueError("no fixed device raster profile")
    return ImageOps.fit(photo.convert("RGB"), tuple(profile["device_pixels"]), method=Image.Resampling.LANCZOS)
```

- [ ] **Step 4: Run tests and commit GREEN**

```bash
.venv/bin/pytest skills/creating-print-ready-instant-photos/tests/test_optional_exports.py -v
git add skills/creating-print-ready-instant-photos/scripts/instant_photo.py skills/creating-print-ready-instant-photos/tests/test_optional_exports.py
git commit -m "feat: add optional instant photo print exports"
```

Expected: all optional-export tests pass.

### Task 7: Author the minimal Skill from observed failures

**Files:**
- Modify: `skills/creating-print-ready-instant-photos/SKILL.md`
- Modify: `skills/creating-print-ready-instant-photos/agents/openai.yaml`
- Create: `skills/creating-print-ready-instant-photos/references/instant-film-characteristics.md`
- Create: `skills/creating-print-ready-instant-photos/tests/evals/postskill-results.json`

**Interfaces:**
- Consumes: baseline failures, CLI commands, and format profiles.
- Produces: discoverable guidance under 500 words and matching UI metadata.

- [ ] **Step 1: Replace the generated SKILL.md with a failure-shaped contract**

Use exactly this frontmatter:

```yaml
---
name: creating-print-ready-instant-photos
description: Use when attached portraits, group photos, or person-and-pet images need a print-ready instant-photo, Polaroid, Instax, 拍立得, 即时成像, 相纸, 人像, or 送洗 treatment.
---
```

Write imperative English sections in this order: overview, automatic workflow, protected-subject contract, crop/outpaint selection, deterministic commands, fallback order, quality gate, and reference routing. State the positive output shape instead of a long prohibition list. Keep `wc -w SKILL.md` below 500.

- [ ] **Step 2: Write the rendering reference**

Create a source-linked comparison table for fresh Instax, fresh Polaroid, and optional aged rendering. Include the exact subject-adjustment bounds. State that aged rendering is never selected implicitly. Link the four manufacturer sources from the design specification.

- [ ] **Step 3: Regenerate `agents/openai.yaml`**

```bash
.venv/bin/python /Users/moonsanger/.codex/skills/.system/skill-creator/scripts/generate_openai_yaml.py skills/creating-print-ready-instant-photos --interface 'display_name=Print-Ready Instant Photos' --interface 'short_description=Create faithful, print-ready instant photos' --interface 'default_prompt=Use $creating-print-ready-instant-photos to process the attached image.'
```

Expected: quoted interface strings and no icon, brand color, or unrequested dependency fields.

- [ ] **Step 4: Validate structure and discovery metadata**

```bash
.venv/bin/python /Users/moonsanger/.codex/skills/.system/skill-creator/scripts/quick_validate.py skills/creating-print-ready-instant-photos
wc -w skills/creating-print-ready-instant-photos/SKILL.md
```

Expected: validation succeeds and word count is below 500.

- [ ] **Step 5: Run GREEN micro-tests with the skill**

Run five fresh-context repetitions of the same micro-test prompt, explicitly loading the skill from its repository path. Record every raw response and manual score in `postskill-results.json`, initialized as:

```json
{"micro_test": [], "application_scenarios": []}
```

Success requires all five responses to converge on the protected-subject, dual-candidate, deterministic-export contract without merely echoing the Skill.

- [ ] **Step 6: Refactor only observed gaps and revalidate**

For a new loophole, revise the smallest relevant section and rerun the affected five-repetition test. Add no hypothetical rules. Rerun the validator and word-count check.

- [ ] **Step 7: Commit the validated guidance**

```bash
git add skills/creating-print-ready-instant-photos/SKILL.md skills/creating-print-ready-instant-photos/agents/openai.yaml skills/creating-print-ready-instant-photos/references skills/creating-print-ready-instant-photos/tests/evals/postskill-results.json
git commit -m "feat: teach print-ready instant photo workflow"
```

### Task 8: Forward-test complete image workflows and close visual gaps

**Files:**
- Modify only when evidence requires: `skills/creating-print-ready-instant-photos/SKILL.md`
- Modify only when evidence requires: `skills/creating-print-ready-instant-photos/scripts/instant_photo.py`
- Modify: `skills/creating-print-ready-instant-photos/tests/evals/postskill-results.json`

**Interfaces:**
- Consumes: three fictional fixtures and the complete skill.
- Produces: verified end-to-end outputs and raw forward-test records.

- [ ] **Step 1: Run three independent skill-enabled tasks**

Dispatch one fresh agent per fixture using the generic prompt required by Skill Creator:

```text
Use $creating-print-ready-instant-photos at /Users/moonsanger/Desktop/SJTU/prompt/codex-image-skills/skills/creating-print-ready-instant-photos to process the attached image.
```

Do not include the expected format, weaknesses, or intended candidate choice. Require a manifest, selected-candidate rationale, print file, preview file, and verification result. Save each run under `skills/creating-print-ready-instant-photos/tests/generated/{scenario-id}/`.

- [ ] **Step 2: Inspect every visual result**

Open original, crop candidate, outpaint candidate, selected composite, print front, and preview. Score identity, crop safety, seams, composition, rendering restraint, border geometry, and print/preview separation. Append raw artifact paths and scores to `postskill-results.json`.

- [ ] **Step 3: Verify every print mechanically**

For all three generated result directories, run:

```bash
for result_dir in skills/creating-print-ready-instant-photos/tests/generated/*; do
  .venv/bin/python skills/creating-print-ready-instant-photos/scripts/instant_photo.py verify "$result_dir"/*-print-300ppi.jpg --manifest "$result_dir/manifest.json"
done
```

Expected: every invocation exits 0 and prints an empty JSON error list.

- [ ] **Step 4: Apply evidence-based fixes with RED-GREEN cycles**

For a script defect, add one focused failing test, verify its expected failure, make the smallest fix, and rerun that test. For a guidance defect, preserve the raw response, tighten the corresponding positive contract, and rerun the affected fresh-context scenario.

- [ ] **Step 5: Run the complete local suite and commit**

```bash
.venv/bin/pytest -v
.venv/bin/python /Users/moonsanger/.codex/skills/.system/skill-creator/scripts/quick_validate.py skills/creating-print-ready-instant-photos
git diff --check
git add skills/creating-print-ready-instant-photos
git commit -m "test: verify instant photo workflows"
```

Expected: all tests pass, validation succeeds, and diff check is clean.

### Task 9: Add public repository documentation and MIT license

**Files:**
- Create: `LICENSE`
- Create: `README.md`

**Interfaces:**
- Produces: public installation and usage documentation without duplicating the Skill body.

- [ ] **Step 1: Add the standard MIT license**

Use `Copyright (c) 2026 moonsanger` followed by the complete standard MIT permission grant, notice-retention condition, and warranty/liability disclaimer. Do not place a second license in the skill folder.

- [ ] **Step 2: Write the repository README**

Include: repository purpose, available-skill table, installation from the GitHub repository subdirectory, minimal invocation, default and optional outputs, dependency setup, privacy note, physical-print limitations, and source acknowledgements. State that the project is not affiliated with Fujifilm or Polaroid and that trademarks belong to their owners.

- [ ] **Step 3: Verify documentation against the repository**

```bash
rg -n 'TB[D]|TO[D]O|PLACEHOLDE[R]' README.md LICENSE skills || true
git diff --check
.venv/bin/pytest -v
.venv/bin/python /Users/moonsanger/.codex/skills/.system/skill-creator/scripts/quick_validate.py skills/creating-print-ready-instant-photos
```

Expected: no placeholder matches, clean diff, passing tests, successful validation.

- [ ] **Step 4: Commit repository documentation**

```bash
git add LICENSE README.md
git commit -m "docs: prepare public image skills repository"
```

### Task 10: Perform final verification and publish the public repository

**Files:**
- No new files expected.
- Inspect: complete tracked tree and Git history.

**Interfaces:**
- Consumes: clean, verified `main` branch.
- Produces: public GitHub URL with pushed `main`.

- [ ] **Step 1: Invoke completion and GitHub safeguards**

Read and follow `superpowers:verification-before-completion` and `github:yeet`. This is a new repository’s initial publication, so no meaningful draft PR exists; publish the verified initial history directly to `main` rather than inventing a PR against an empty remote.

- [ ] **Step 2: Confirm exact local scope and GitHub prerequisites**

```bash
git status -sb
git diff --stat
git log --oneline --decorate --max-count=12
gh --version
gh auth status
```

Expected: `main`, clean worktree, only intentional commits, installed `gh`, and successful authentication. If authentication fails, stop and ask the user to run `gh auth login`.

- [ ] **Step 3: Run the final clean verification suite**

```bash
.venv/bin/pytest -v
.venv/bin/python /Users/moonsanger/.codex/skills/.system/skill-creator/scripts/quick_validate.py skills/creating-print-ready-instant-photos
git diff --check
git status --short
```

Expected: all tests pass, validation succeeds, and the last two commands emit nothing.

- [ ] **Step 4: Create and push the public repository**

Resolve the authenticated owner and check the exact target first:

```bash
GH_LOGIN=$(gh api user --jq .login)
gh repo view "$GH_LOGIN/codex-image-skills"
```

Expected: not found for the authenticated account. Then run:

```bash
gh repo create codex-image-skills --public --source=. --remote=origin --push
```

If the name exists, do not rename or overwrite anything; ask the user to choose the existing repository or a new name.

- [ ] **Step 5: Verify remote publication**

```bash
git remote -v
git status -sb
gh repo view --json nameWithOwner,url,visibility,defaultBranchRef
```

Expected: `origin` is the new repository, local `main` tracks `origin/main`, visibility is `PUBLIC`, and default branch is `main`.

- [ ] **Step 6: Report the release**

Return the GitHub URL, skill subdirectory, final commit, test count, validator result, and minimal invocation. Limit visual-fidelity claims to the tested fictional fixtures and invite calibration with a personal photo.
