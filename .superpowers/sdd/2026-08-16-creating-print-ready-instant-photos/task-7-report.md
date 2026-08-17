# Task 7 report: print-ready instant-photo skill

## Result

Replaced the generated skill with a 356-word, imperative workflow under the
required frontmatter. Added fresh-film rendering guidance, source links, and
matching UI metadata.

## Validation

```text
.venv/bin/python /Users/moonsanger/.codex/skills/.system/skill-creator/scripts/quick_validate.py skills/creating-print-ready-instant-photos
Skill is valid!

wc -w skills/creating-print-ready-instant-photos/SKILL.md
356 skills/creating-print-ready-instant-photos/SKILL.md
```

The post-skill JSON parsed successfully and `git diff --check` was clean.

## Evaluation provenance

The existing five-repetition baseline supplied the RED evidence: it omitted
physical output details and crop/outpaint comparison, and sometimes claimed
subject preservation without source re-composition. Two fresh-context
repetitions loaded the repository SKILL.md before the first GREEN pass. One
called the second candidate an extension and omitted both re-composition and
the complete command sequence. The smallest observed-gap edit required those
delivery-plan elements explicitly.

Five new, fresh-context repetitions then loaded the repository SKILL.md with
the same edge-dog portrait prompt. All five passed manual checks for protected
subjects, a safe crop plus surrounding-only outpaint with complete-source
re-composition, deterministic export/verification, and task-specific rather
than echoed responses. Every raw response and score, including the two
pre-refactor probes, is recorded in
`skills/creating-print-ready-instant-photos/tests/evals/postskill-results.json`.

## Commit

`50da1e0fba1ff5c7a5e3206526ec3ea69f15d14b` —
`feat: teach print-ready instant photo workflow`

## Concerns

The micro-test used a hypothetical attached image and a read-only planning
response; it validates instruction following, not pixel-level rendering.
