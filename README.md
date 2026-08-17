# Print-Ready Instant Photo Skill

A public Codex skill for turning attached portraits, group photos, event photos, and person-and-pet images into authentic fresh instant-film outputs.

The intended user flow is deliberately short:

```text
使用 creating-print-ready-instant-photos Skill 处理图像。
```

Users do not need to describe crop rules, film geometry, prompt wording, local scripts, Python packages, or command-line steps. The skill instructs Codex to use the available image editing capability directly and return the processed image.

## What It Controls

- preserves faces, identity, expressions, bodies, clothing, hands, pets, and important objects
- chooses Instax Wide, Instax Mini, or classic Polaroid-style geometry from the image shape
- makes the output canvas the instant-film sheet itself, with no outside mockup background
- avoids tabletop scenes, drop shadows, extra white pages, side seam artifacts, fake captions, scratches, and heavy vintage damage
- adds fresh instant-camera rendering: mild softness, limited dynamic range, flash-like foreground emphasis, chemical color diffusion, fine grain, and subtle development unevenness

## Install

Copy the skill folder into your Codex skills directory:

```bash
git clone https://github.com/Moonsanger/print-ready-instant-photo-skill.git
cp -R print-ready-instant-photo-skill/skills/creating-print-ready-instant-photos "$CODEX_HOME/skills/"
```

## Repository Contents

```text
skills/creating-print-ready-instant-photos/
  SKILL.md
  agents/openai.yaml
  references/instant-film-characteristics.md
```

There are no required local runtime dependencies.

## Notes

This project is independent and is not affiliated with or endorsed by Fujifilm, Instax, or Polaroid. Product names are used only to describe visual formats and user intent.

MIT licensed. See [LICENSE](LICENSE).
