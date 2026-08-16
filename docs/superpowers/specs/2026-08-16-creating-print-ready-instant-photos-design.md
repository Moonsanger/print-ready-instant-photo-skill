# Creating Print-Ready Instant Photos — Design

## Purpose

Create a Codex Desktop skill that turns attached portraits into physically accurate, print-ready instant-photo images from a minimal invocation such as “use this skill to process the image.” The skill must preserve the identity and geometry of every person and pet, make subjects stand out through restrained composition and tonal adjustments, and produce files that can plausibly substitute for the front of a freshly developed instant photograph after printing.

The public repository will be named `codex-image-skills`, use the MIT license, and allow future image skills to be added alongside this one. The skill name will be `creating-print-ready-instant-photos`; its UI display name will be “Print-Ready Instant Photos.”

## Scope

### Default behavior

- Accept one or more attached photographs and process each independently.
- Require no format, style, or printing terminology in the invocation.
- Automatically choose an instant-film format and orientation.
- Automatically compare a conservative crop with a subject-aware outpaint when adaptation is needed.
- Default to a restrained, freshly developed modern instant-film rendering.
- Deliver a 300 PPI print-ready front and a phone-friendly preview for every successful input.

### Optional behavior

- Honor explicit requests for a particular supported format or style intensity.
- Generate device-specific image files, home-print sheets with cut marks, or a generic two-sided-print back only when requested.
- Do not reproduce vendor logos, trademarks, serial markings, or proprietary reverse-side artwork.

### Out of scope for the first version

- Reconstructing the chemical, thickness, stiffness, or tactile behavior of genuine instant film.
- Guaranteeing identical color across uncalibrated displays, consumer printers, and photo labs.
- Heavy aging effects by default, including yellowing, scratches, dust, or severe chemical damage.
- Geometric retouching of faces, bodies, poses, clothing, or pets.

## Supported formats

Store the following physical dimensions in one machine-readable profile file and treat that file as the single source of truth. Permit rotation of the entire sheet to suit landscape or portrait compositions.

| Format | Outer size | Image area | Primary source |
| --- | --- | --- | --- |
| Fujifilm Instax Mini | 54 × 86 mm | 46 × 62 mm | Fujifilm film specifications |
| Fujifilm Instax Square | 86 × 72 mm | 62 × 62 mm | Fujifilm film specifications |
| Fujifilm Instax Wide | 108 × 86 mm | 99 × 62 mm | Fujifilm film specifications |
| Polaroid i-Type / 600 | 88 × 107 mm | 79 × 77 mm | Polaroid film specifications |
| Polaroid Go | 53.9 × 66.6 mm | 47 × 46 mm | Polaroid film specifications |

Sources:

- Fujifilm: <https://www.fujifilm.com/us/en/consumer/instax/film>
- Fujifilm Instax technical data: <https://asset.fujifilm.com/master/apac/files/2020-06/acf110878e2c263a1a0c13b762fb1cbe/instax_datasheet.pdf>
- Polaroid i-Type: <https://www.polaroid.com/en_us/products/color-itype-instant-film>
- Polaroid Go: <https://www.polaroid.com/en_us/products/color-go-instant-film>

Recheck vendor pages before changing a stored profile. Convert millimeters to pixels with `round(mm / 25.4 * 300)` for generic print-ready exports. Keep device-native raster dimensions separate from physical 300 PPI dimensions.

## Authentic visual characteristics

Do not equate instant photography with a generic vintage filter.

- Model modern Instax as relatively clear and sharp, with fine ISO 800 grain, vivid color, and natural skin tones.
- Model modern Polaroid as slightly softer and more variable in color and contrast, with rich texture and restrained, plausible color shifts.
- Preserve highlights and shadows less clinically than a digital camera while avoiding crushed blacks, clipped skin, or artificial HDR.
- Use subtle, spatially varied grain rather than a uniform noise overlay.
- Use an off-white, gently textured paper border. Keep the print-ready border flat and shadow-free.
- Reserve shadows, tabletop context, and stronger paper relief for the phone preview only.
- Do not add random light leaks, scratches, fingerprints, dust, dates, handwriting, or chemistry streaks in the default style.

Relevant manufacturer statements:

- Fujifilm describes Instax film as producing sharp, clear images, vivid colors, natural skin tones, and fine ISO 800 grain: <https://www.fujifilm.com/us/en/consumer/instax/film/mini>
- Polaroid describes analog instant output as introducing material-dependent color shifts and contrast changes: <https://support.polaroid.com/hc/en-us/articles/206968167-How-do-I-create-the-best-picture-with-Polaroid-Lab>

## Architecture

Use a hybrid pipeline with three layers.

### 1. Subject and composition analysis

Inspect each input for:

- pixel dimensions and orientation;
- the number and position of people and pets;
- protected faces, hair, limbs, poses, clothing, and important carried objects;
- available negative space and background continuity;
- likely suitability of each supported format and orientation.

Use subject count and layout as composition signals. For example, a horizontal group may favor Instax Wide, while a centered portrait may favor Mini, Square, classic Polaroid, or Go. Format choice must minimize disruptive adaptation rather than imitate a fixed brand preference.

### 2. Dual-candidate adaptation

If the source does not already fit a target image area, prepare two candidates:

#### Conservative crop candidate

- Crop no more than 10% of the original image area.
- Never intersect a protected person, pet, limb, hair region, or important carried object.
- Prefer small edge removals that improve subject placement and eliminate distracting empty space.

#### Subject-aware outpaint candidate

- Keep the complete original image and generate only the surrounding area needed by the selected image-area ratio.
- Match scene perspective, illumination, depth, texture, and semantic content.
- Prohibit new people, pets, limbs, faces, text, or salient objects unless continuity makes a nonsalient fragment unavoidable.
- Re-composite the entire original-image rectangle after generation so no generated alteration of the source region can enter the final composite.

Evaluate candidates using hard constraints first, then rank acceptable candidates by subject integrity, subject prominence, compositional balance, adaptation size, seam quality, and background plausibility. Select the better candidate automatically. If neither qualifies, preserve the full source and use a conservative coordinated extension rather than force an unsafe crop or implausible scene.

### 3. Deterministic rendering and export

Apply film rendering, paper construction, output sizing, metadata, and verification with a bundled deterministic script. The image-generation tool must not draw the paper border or set final physical dimensions.

Use geometry-preserving adjustments only. Subject emphasis may use a broad, feathered focal mask with conservative limits: lift the subject by no more than 0.3 EV, increase local contrast by no more than 8%, reduce background saturation by no more than 5%, and darken the outer edge by no more than 0.2 EV. Never synthesize strong bokeh, halos, relighting, skin smoothing, or facial detail.

## Components

```text
codex-image-skills/
├── LICENSE
├── docs/
│   └── superpowers/
│       ├── specs/
│       │   └── 2026-08-16-creating-print-ready-instant-photos-design.md
│       └── plans/
├── skills/
│   └── creating-print-ready-instant-photos/
│       ├── SKILL.md
│       ├── agents/
│       │   └── openai.yaml
│       ├── scripts/
│       │   └── instant_photo.py
│       ├── references/
│       │   ├── format-profiles.json
│       │   └── instant-film-characteristics.md
│       └── tests/
└── README.md
```

- `SKILL.md`: concise English orchestration, automatic decisions, protection rules, quality gates, and fallbacks. Its trigger description must include English terms and Chinese keywords such as 拍立得, 即时成像, 相纸, 人像, and 送洗.
- `agents/openai.yaml`: UI metadata and a minimal default prompt requiring only an attached image.
- `scripts/instant_photo.py`: one command-line entry point for inspection, canvas preparation, crop-limit enforcement, source re-compositing, film rendering, paper construction, export, print-sheet generation, and verification.
- `references/format-profiles.json`: canonical physical and device profiles with source URLs and access dates.
- `references/instant-film-characteristics.md`: restrained rendering guidance and distinctions between modern Instax, modern Polaroid, and optional aged styles.
- `tests/`: automated checks for script behavior and format integrity.

The repository-level `README.md` is allowed as public repository documentation; no extra README or auxiliary guides belong inside the skill folder.

## Data flow

For each input image:

1. Validate and normalize orientation without discarding source data. Never overwrite the source file or destructively resize it during intermediate processing.
2. Inspect subjects and define protected regions and a focal point.
3. Rank format and orientation candidates.
4. If adaptation is unnecessary, retain the complete source composition.
5. Otherwise prepare a crop candidate and an outpaint guide.
6. Generate the outpainted surroundings with Codex Desktop image editing.
7. Re-composite the original source rectangle into the outpaint candidate.
8. Compare valid crop and outpaint candidates and select the stronger composition.
9. Apply restrained subject emphasis and the chosen format’s fresh-film rendering.
10. Fit the rendered image into the exact image area and construct the paper border.
11. Export and verify the print-ready front and phone preview.
12. Continue to the next input regardless of the current item’s result.

## Output contract

### Default print-ready front

- High-quality sRGB JPEG.
- Exact outer-sheet pixel dimensions for the selected millimeter size at 300 PPI.
- Embedded 300 PPI density metadata and sRGB color profile.
- No transparency, exterior background, drop shadow, cut marks, text, or logos.
- Descriptive filename containing the source stem, format, orientation, and `print-300ppi`.

### Default phone preview

- sRGB JPEG sized for convenient phone viewing.
- May show a neutral background, a restrained shadow, and subtle paper depth.
- Must be visibly labeled by filename as a preview and never be confused with the print file.

### Optional exports

- Device-ready image-area files using the current vendor-specific raster and aspect requirements.
- A4 or 6-inch print sheets with cut marks and verified physical scaling.
- A generic, trademark-free back suitable for optional two-sided printing.

## Error handling and fallbacks

- Missing image: ask the user to attach one image or a batch.
- Unsupported or unreadable image: report the specific file and continue the batch.
- Metadata orientation conflict: normalize from EXIF and verify visual orientation before composition.
- Unsafe crop: reject it rather than relax the 10% or protected-subject constraints.
- Implausible outpaint: retry once with a more constrained prompt and smaller semantic scope.
- Second outpaint failure: use a valid crop candidate.
- No safe crop and no valid outpaint: preserve the full source and apply conservative coordinated extension.
- Low resolution: create the result, avoid aggressive sharpening, and report that physical print sharpness may be limited.
- Render or export failure: retain intermediates needed for diagnosis, report the failed input, and continue the batch.

## Quality gates

An item passes only when all applicable checks succeed:

- Every protected subject remains recognizable and geometrically unchanged.
- No protected subject or important object is cropped.
- Removed source area is at most 10%.
- Outpaint contains no duplicated or malformed salient content and has no visible boundary seam.
- Subject emphasis is restrained and free of halos, synthetic bokeh, or beauty retouching.
- Outer and image-area geometry matches the selected format profile.
- Print output has the expected pixel dimensions, 300 PPI metadata, sRGB profile, and no alpha channel.
- Print output contains no exterior shadow, text, or brand mark.
- Preview and print filenames cannot be confused.

## Testing strategy

Follow test-driven skill development.

### RED: baseline behavior

Run realistic tasks through independent agents without the skill and preserve their raw outputs. Cover pressures that tempt an agent to use one-pass generation, alter a face, ignore physical dimensions, overuse vintage effects, or skip validation. Record concrete failures before authoring the skill.

### GREEN: minimal skill and script

Create the smallest guidance and deterministic implementation that correct the observed failures. Run automated tests and repeat the same agent scenarios with the skill loaded.

### REFACTOR: close gaps

Inspect new failures, tighten positive output contracts or conditional rules, and rerun the affected cases. Avoid adding rules unrelated to an observed failure or confirmed requirement.

### Automated script coverage

- all five outer and image-area profiles in both permitted orientations;
- millimeter-to-pixel rounding and 300 PPI metadata;
- crop-area calculation and the 10% hard limit;
- source coordinate mapping and re-compositing;
- sRGB conversion, alpha removal, and filename contracts;
- batch isolation when one file is unreadable;
- optional print-sheet physical scaling.

### Visual fixtures

Use fictional, privacy-safe images for at least:

- a single vertical portrait;
- a horizontal group;
- a person with a pet;
- a subject close to an edge;
- a low-resolution source;
- a mixed batch containing one invalid input.

Review identity, composition, seams, rendering restraint, paper geometry, and print suitability. Do not publish test portraits unless their license or generated status permits redistribution.

## Repository and release

- Initialize `codex-image-skills` on the `main` branch.
- Apply the MIT license at repository level.
- Keep this skill under `skills/creating-print-ready-instant-photos/` so future skills can coexist.
- Validate the skill folder with the official skill validator.
- Run all automated and forward tests before claiming completion.
- Commit intentionally and create a new public GitHub repository only after local verification passes.
- Push the verified `main` branch and report the repository URL and installation path.

## Acceptance criteria

The design is implemented when:

1. A user can attach one or more photos and invoke the skill without writing format or style parameters.
2. The skill automatically selects among five supported instant-film formats.
3. It compares a crop candidate and an outpaint candidate whenever adaptation is needed.
4. Cropping never removes more than 10% of source area or intersects a protected subject.
5. Generated pixels cannot replace the original source region in an outpaint result.
6. People and pets remain geometrically unchanged while receiving only restrained photographic adjustments.
7. Each successful input produces a verified 300 PPI print front and a distinct phone preview.
8. Optional device, print-sheet, and generic-back exports are available on explicit request.
9. Batch failures are isolated and reported per file.
10. Automated tests, skill validation, and independent forward tests pass before GitHub publication.
