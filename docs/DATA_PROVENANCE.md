# Data provenance

Every fixture is simulated by `src/campaignlens/fixtures.py` (version 0.1.0, seed 42, Python's `random`). No account, business or person is described, so no permission or retrieval date applies.

- `demo/`: 60 days from 1 May 2026, four campaigns, two channels, two segments. It includes a campaign active for only 31 days, a free launch week for C04, a C04 segment without conversions, and spend four times the usual level for C02 on 10 June.
- `golden/`: one row checked by hand.
- `invalid/`: one good row and four bad ones.

| File | SHA-256 |
|---|---|
| `demo/campaigns.csv` | `3ce33c6a0cbb900807af174275dd25389f6fa35b5b4c7182edf2bcd24a48b69e` |
| `demo/performance.csv` | `fd8d683376ecd37b82ab890086b2c0e6db9afc076ddc027f896340488a3c29c1` |
| `golden/campaigns.csv` | `7ebc71cf8a6fd0d3532753c7d3728a936f49d592684419aae88ecc51a643dc2b` |
| `golden/performance.csv` | `9636cb0ce07f99c8599f96e4509f777f2e7d54a55d0f02ea4fd5e42ea2f3ecff` |
| `invalid/campaigns.csv` | `7ebc71cf8a6fd0d3532753c7d3728a936f49d592684419aae88ecc51a643dc2b` |
| `invalid/performance.csv` | `d6e8fedf09514565a89bc1c0e12547768b7284f8c3990b44e6a6a040556c0974` |

Recreate them with `python run.py fixtures`. A test compares the committed files with fresh output byte for byte. `docs/sample/` was exported from the demo snapshot.
