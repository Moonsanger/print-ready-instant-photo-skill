# Codex Image Skills

Reusable Codex skills for faithful, practical image transformations. The first skill converts attached portraits, group photos, and person-and-pet images into fresh instant-photo designs while protecting the original subjects.

## Available skills

| Skill | Purpose |
| --- | --- |
| `creating-print-ready-instant-photos` | Automatically selects an Instax or Polaroid-style format, compares safe crop and surrounding-only outpaint, and creates print-ready and preview images. |

## Install

Clone this repository, then copy the skill subdirectory into your Codex skills directory:

```bash
git clone https://github.com/moonsanger/codex-image-skills.git
cp -R codex-image-skills/skills/creating-print-ready-instant-photos "$CODEX_HOME/skills/"
```

For local script use, install the development dependencies:

```bash
python -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
```

## Use

Attach one or more images and say:

> 使用 `creating-print-ready-instant-photos` Skill 处理图像。

No crop, outpaint, format, or export terminology is required from the user. The skill preserves people, pets, clothing, pose, and important carried objects; it adapts only a small safe crop or the surrounding background.

Default delivery contains:

- an sRGB, 300 PPI, exact-size print-front JPEG;
- a separate mobile preview JPEG.

Optional delivery can include an Instax device-raster image, an A4 or 6×4-inch print sheet, and a trademark-free generic reverse side.

## Privacy and printing

Images are processed by the model and tools available in the active Codex environment. Review your environment's data controls before using private photographs. Source files should stay local unless the user explicitly chooses an external service.

The generated files use manufacturer-published physical dimensions, but printer scaling, paper, ink, color management, and lab tolerances affect the final result. Disable “fit to page,” print at 100%, and verify one test print before producing a batch.

## Sources and trademarks

Physical formats are derived from publicly available Fujifilm Instax Mini, Square, and Wide specifications and Polaroid i-Type/600 and Go specifications. Source links and rendering notes are recorded in [`instant-film-characteristics.md`](skills/creating-print-ready-instant-photos/references/instant-film-characteristics.md) and [`format-profiles.json`](skills/creating-print-ready-instant-photos/references/format-profiles.json).

This project is independent and is not affiliated with or endorsed by Fujifilm or Polaroid. Instax, Polaroid, and other trademarks belong to their respective owners.

## License

MIT — see [`LICENSE`](LICENSE).
