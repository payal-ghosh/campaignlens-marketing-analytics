# Requirements and evidence

Tests are in `tests/`; the ID is part of each test name.

| ID | Behaviour | Evidence |
|---|---|---|
| M01 | Grain, dates, references and funnel checked; batch quarantined | `test_M01_*` |
| M02 | Staged, reconciled, swapped in one transaction; repeats ignored | `test_M02_*` |
| M03 | Ratios match the hand-checked row | `test_M03_*` |
| M04 | Zero denominators unavailable, real zeros kept | `test_M04_*` |
| M05 | Filters intersect; reset restores everything | `test_M05_*` |
| M06 | Previous equal period; no change shown over gaps | `test_M06_*` |
| M07 | Weighted roll-up | `test_M07_*` |
| M08 | Spend alert threshold | `test_M08_*` |
| M09 | CSV, Excel, HTML and SQL agree | `test_M09_*`; `check_excel.ps1` matched all 11 totals in Microsoft Excel on 28 December 2026 |
| M10 | Aggregate-only feed | `test_M10_*` |
| C01 | Repeatable load, scoped reset | `test_M02_*`, `test_C01_*`; clean install **not verified** |
| C02 | Localhost, read-only viewer | `run.py view` binds to 127.0.0.1; `cloud_app.py` is the public version; the viewer opens the database read-only |
| C03 | 25 MiB and 100,000-row limits | `test_C03_*` |
| C04 | Unicode, exact money, formula-safe text | `test_C04_*` |
| C05 | Empty, no-match and error states; 360 and 1366 px | `test_M05_viewer_states`, `docs/screenshots/`. Keyboard and screen-reader use **not tested** |
| C06 | Previous snapshot survives failure; log has no row data | `test_M02_*` |
| C07 | p95 under 2 s | 118 ms over 30 warm reads (`tests/bench.py`; Ryzen 7 260, 23 GB, Windows 11). Target hardware **not tested** |
| C08 | Simulated data with provenance | `test_C08_*`, [DATA_PROVENANCE.md](DATA_PROVENANCE.md) |

## Open

- Native Power BI report: [POWER_BI.md](POWER_BI.md).
- Install from `requirements.lock` in a clean environment.
- Repeat the timing on a 4-core, 8 GB computer.
- Keyboard check and the owner's manual walkthrough.
