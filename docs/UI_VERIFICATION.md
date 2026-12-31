# Interface verification

Checked on 31 December 2026 after the redesign, on a developer's computer with made-up data.

## What changed

Daily spend is a skyline in which flagged days turn pink. Discs compare cost with revenue. The tables below still hold the exact figures.

## Evidence

- `python -m unittest`: 28 tests passed.
- Chromium at 1366 and 360 px: no page overflow and no script errors. Wide tables and pictures scroll inside their own frames.
- The demo recording runs through the main steps and stops if one gives the wrong result.

[Desktop](screenshots/viewer-1366.png) · [Phone](screenshots/viewer-360.png)

## Limits

The phone check uses a narrow browser window, not a real phone. Safari, Firefox and screen readers were not checked. The fonts need an internet connection; without one, system fonts are used.
