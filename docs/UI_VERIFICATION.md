# Interface verification

GitHub baseline: `payal-ghosh/campaignlens-marketing-analytics`, branch `work/initial-build`, commit `7de3b91`. The remote commit matched the clean local checkout before this change. Results below describe the subsequent local refinements, checked on 28 December 2026.

## Presentation

Metric cards wrap into two columns on phones. Chart labels and hover details remain available, and wheel and touch gestures scroll the report. The existing offline HTML report was also checked.

The look follows [ReUI](https://reui.io): neutral surfaces, thin borders, compact controls and restrained status colours. It uses the existing app stack; no ReUI source or new package installation was needed.

## Evidence

`python -m unittest`: **24 tests passed**. Installed Chromium with Playwright, synthetic data in separate demo stores:

- 1366px, light: passed (3 screen checks).
- 360px, light: passed (3 screen checks).
- 390px, dark: passed (3 screen checks).

- wheel over chart scrolls the page.
- channel filter, reset and three downloads.
- touch swipe over chart scrolls the page.

No page overflow, clipped form controls, browser script errors or external HTTP requests were observed. Wide tables scroll within their own frames.

[Desktop](screenshots/viewer-1366.png) · [Phone](screenshots/viewer-360.png) · [Phone, dark](screenshots/viewer-390-dark.png)

## Limits

Phone checks use Chromium touch emulation. Physical iOS/Android devices, Safari, Firefox and screen readers were not checked. Existing product limitations remain in the README.

## Filter reset correction, 29 December 2026

Reset now assigns the full date range and All to each filter, rather than deleting widget state. This fixes the browser displaying Social while showing totals for all channels. All 24 automated tests passed again; the 1366px light, 360px light and 390px dark browser checks passed with assertions that all three dropdowns visibly return to All.
