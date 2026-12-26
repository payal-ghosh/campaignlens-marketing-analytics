# Handoff

**What it is:** a local campaign analytics tool. Python and DuckDB. Nothing is deployed.

**Exists:** `src/campaignlens/` with `validate.py` (file checks), `store.py` (staging, reconciliation, snapshot swap), `schema.sql` (tables and views), `queries.py` (filters, totals, comparison) and `fixtures.py` (simulated data, seed 42).

**Checked by hand only:** the demo fixture loads, loading it again changes nothing, and the planted spend spike on 10 June 2026 is flagged.

**Missing:** `cli.py`, exports (CSV, Excel, offline HTML, `summary_v1` JSON), the viewer, tests, pinned dependencies and full documentation.
