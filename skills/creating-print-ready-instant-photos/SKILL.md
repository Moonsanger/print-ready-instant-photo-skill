---
name: creating-print-ready-instant-photos
description: Use when attached portraits, group photos, person-and-pet images, or event photos need a Polaroid, Instax, 拍立得, 即时成像, instant-film, 相纸, or print-like transformation.
---

# Creating Print-Ready Instant Photos

## Core Rule

Transform attached images directly with the available image editing tool. Do not require local scripts, Python packages, command-line setup, or user prompt details. Lead the prompt with instant-film adjectives before geometry so the result is not a crisp digital photo inside a border.

## Subject Protection

Preserve each person's and pet's identity, face, eyes, expression, hair, body shape, pose, clothing, hands, accessories, carried objects, and relative position. Do not beautify, slim, age, repaint, replace, or hallucinate subjects. If framing needs adaptation, crop low-value surroundings or extend background only.

## Choose Film Type

Use Instax Wide for landscape group/event photos, Instax Mini for vertical single portraits, and classic Polaroid for square-ish portraits or explicit requests. Default to fresh modern film.

## Film Sheet Geometry

The final canvas is the instant-film sheet itself, edge to edge. Show no outside background: no tabletop, drop shadow, outer glow, scanned border shadow, or extra white page.

Create clean physical film geometry:

- off-white matte-satin border with subtle uniform texture
- symmetric left and right borders, modest top border, thicker bottom chemical-pod margin
- straight image window with slightly softened corners
- gently rounded outer corners only; no curled, bent, warped, or photographed-on-surface look

Avoid strong side seams, vertical crease lines, dark outer rim lines, stains, scratches, dust specks, handwriting, logos, watermarks, and fake captions.

## Adjective-First Rendering

Start with tactile instant-film descriptors: creamy off-white, soft-matte, gentle haze, slightly under-sharp, flash-touched foreground, compressed shadows, compressed highlights, chemical color bloom, diffused reds and blues, faint magenta/cyan drift, fine powdery grain, subtle emulsion softness, mild lens falloff, uneven but delicate development density, tactile clean film stock, fresh-not-vintage.

Make the photo area feel optically and chemically exposed by a real instant camera, not a phone photo inside a frame. For night scenes, let neon bloom softly and keep dark water or shadows compressed and grainy. Preserve existing event text when possible; never add new text.

## Prompt Pattern

Use this concise edit prompt shape:

```text
Create an authentic fresh instant-film photograph from the attached image, driven by instant-camera visual adjectives first: creamy off-white, soft-matte, gentle haze, slightly under-sharp, flash-touched foreground, compressed shadows, compressed highlights, chemical color bloom, diffused colors, faint magenta/cyan drift, fine powdery grain, subtle emulsion softness, mild lens falloff, uneven but delicate development density, tactile clean film stock, fresh-not-vintage.
Make the photo area feel optically and chemically exposed by a real instant camera, not like a crisp phone photo placed in a border.
The final canvas is the instant film sheet itself, edge to edge: no outside background, no drop shadow, no tabletop, no mockup.
Use [Instax Wide / classic Polaroid / Instax Mini] geometry with an off-white matte border, straight image window, and thicker bottom chemical-pod margin.
Preserve all subjects exactly: identity, faces, expressions, hair, bodies, poses, clothing, hands, accessories, and relative positions.
Fresh film only; avoid digital clarity, glossy poster sharpness, aging, dirt, scratches, handwriting, logos, warped paper, side seam lines, dark outer rim lines, fake text, fake people, altered faces, and distorted hands.
```

## Quality Check

Before delivery, inspect whether the output is an edge-to-edge film sheet rather than a product mockup. Retry once for outside whitespace, table/background, film shadow, border defects, altered faces, distorted hands, or heavy vintage damage. Save into the project only when it is a reusable demo or asset.

## Reference Routing

Read `references/instant-film-characteristics.md` when more film adjectives or geometry reminders are needed.
