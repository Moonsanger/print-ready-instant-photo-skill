# Task 5 Report — Instant Photo Workflow CLI

## Commit

`f48fafa165bcc20c6c16a705059ebf3e6381ff34` — `feat: add instant photo workflow CLI`

## RED evidence

Added `skills/creating-print-ready-instant-photos/tests/test_cli.py` before CLI implementation and ran:

```bash
.venv/bin/pytest skills/creating-print-ready-instant-photos/tests/test_cli.py -v
```

Result: 5 failed. The script had no command-line subcommands, so `inspect`, `prepare`, `render`, and `verify` returned successfully without their required side effects. The failures covered a mixed good/bad inspect batch, candidate preparation, conservative rendering, required outpaint input and re-compositing, and JSON verification failures.

## GREEN evidence

After implementation, ran:

```bash
.venv/bin/pytest skills/creating-print-ready-instant-photos/tests/test_cli.py -v
.venv/bin/pytest -v
git diff --check
```

Results: the focused CLI suite passed 5/5 and the full suite passed 29/29. `git diff --check` reported no whitespace errors before the feature commit.

## Files

- `skills/creating-print-ready-instant-photos/scripts/instant_photo.py`
- `skills/creating-print-ready-instant-photos/tests/test_cli.py`

## Decisions

- Manifest version 1 records per-item source status, errors, EXIF-normalized dimensions, and chunked SHA-256 hashes. `inspect` writes every item and exits nonzero if any item fails.
- `prepare` writes one manifest plus an unresized crop candidate and an outpaint guide that pastes the complete EXIF-normalized source at the recorded source rectangle. It records `low_print_resolution` when the selected image area cannot reach 300 PPI.
- `render` supports crop, supplied-image outpaint, and conservative edge extension. Outpaint and conservative candidates re-paste the original source rectangle; the conservative blur is overwritten in that rectangle.
- Default output names include source stem, profile, orientation, and distinct print/preview markers. `verify` emits JSON errors and exits nonzero when validation fails.

## Concerns

- The outpaint image is intentionally dimension-checked against the prepared guide before composition. A batch with differently sized prepared canvases therefore needs matching outpaint inputs per item.
- `verify` uses the prepared manifest because it contains the profile needed to validate physical print dimensions.
