---
name: creating-print-ready-instant-photos
description: Use when attached portraits, group photos, or person-and-pet images need a print-ready instant-photo, Polaroid, Instax, 拍立得, 即时成像, 相纸, 人像, or 送洗 treatment.
---

# Creating Print-Ready Instant Photos

## Overview

Process each attached image independently. Accept a minimal invocation, choose the format and orientation automatically, and deliver a fresh-film print front plus preview.

## Automatic Workflow

Normalize EXIF orientation without changing the source. Inspect people, pets, focal placement, negative space, and source resolution. Choose the format that needs the least disruptive adaptation. Use image editing only for surrounding outpaint; let `scripts/instant_photo.py` construct geometry, border, metadata, and exports.

## Protected-Subject Contract

Define protected boxes for every face, hair region, limb, pose, clothing edge, pet, and important carried object. Preserve their geometry and identity. Apply only broad, feathered emphasis: subject lift ≤0.3 EV, local contrast ≤8%, background saturation reduction ≤5%, and edge darkening ≤0.2 EV. Keep skin, faces, bodies, pets, and poses unchanged.

## Crop/Outpaint Selection

Prepare both candidates whenever the source needs adaptation. Accept a crop only when it removes at most 10% of source area and fully contains every protected box. For outpaint, generate only surroundings and re-composite the complete original source rectangle. State the protected-subject decision, both candidates, and that re-composition in the delivery plan. Select the stronger valid candidate; never claim preservation without that re-composite.

## Deterministic Commands

Run this recorded sequence, replacing uppercase values with the prepared paths and decisions:

```text
python scripts/instant_photo.py inspect INPUT [INPUT ...] --output MANIFEST
python scripts/instant_photo.py prepare INPUT --profiles FILE --output-dir DIR --focus X,Y --subject-count N [--protected-box L,T,R,B]
python scripts/instant_photo.py render MANIFEST --selection crop|outpaint|conservative [--outpaint-image PATH] --output-dir DIR
python scripts/instant_photo.py verify OUTPUT --manifest MANIFEST
```

Keep the inspect manifest as an input record; pass `DIR/manifest.json`, written by `prepare`, to `render` and `verify`. Add `--outpaint-image PATH` only for `outpaint`. State these literal default templates, not substitute placeholders: `{stem}-{profile_id}-{orientation}-print-300ppi.jpg` and `{stem}-{profile_id}-{orientation}-preview.jpg`. Keep the print front sRGB, 300 PPI, exact profile geometry, shadow-free, and free of text or logos.

## Fallback Order

Retry implausible outpaint once with a narrower surrounding-area request. Use a valid crop after that failure. Use conservative extension when neither candidate is valid. Continue batch processing after a per-file error and report the affected input.

## Quality Gate

Verify protected-subject integrity, crop safety, source re-composition, seam quality, restrained rendering, exact dimensions, 300 PPI, sRGB, no alpha, and unambiguous filenames before delivery. Report limited print sharpness for low-resolution inputs.

## Reference Routing

Read `references/format-profiles.json` for dimensions and `references/instant-film-characteristics.md` before selecting rendering. Use `device`, `sheet`, or `back` only when explicitly requested.
