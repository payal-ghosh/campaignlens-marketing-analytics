# Handoff

**What it is:** a local campaign analytics tool. Python, DuckDB, Streamlit. The app is live at https://payal-campaignlens.streamlit.app.

**Layout:** `run.py` (commands), `app.py` (viewer), `src/campaignlens/` with `validate.py` (file checks), `store.py` (staging and snapshot swap), `schema.sql` (tables and views), `queries.py` (filters and measures), `export.py`, `fixtures.py`, `cli.py`.

**Look:** electric blue, lime and pink, wide Archivo lettering. Daily spend is a skyline, and a bar turns pink when a campaign passed its limit that day. Discs compare what each campaign cost with what it brought. The discs come from `pictures.py`; colours and fonts are in `.streamlit/config.toml`. There is one colour scheme, not a dark one. Fonts load from Google Fonts, with a system font as the fallback.

**Run and test:** see the README.

**Decisions**
- SQL holds every calculation. The viewer, exports and report only format its results.
- Only the active snapshot is kept. Its ID comes from the two input files.
- DuckDB lets one process write while no other reads, so a refresh fails cleanly while a page is loading. Run it again.
- `summary_v1` is a contract with DraftLane. Changing a field means a new version number.

**Public version:** `cloud_app.py`. `.streamlit/config.toml` must not set a port, because Streamlit's service expects its own; `tests/test_cloud.py` checks this. Use `run.py view` locally: plain `streamlit run` listens on every network interface.

**Demo page:** `docs/index.html`, `demo.mp4` and `demo.jpg`. It stands alone and belongs to this project only. GitHub Pages can serve it from the `docs` folder of `work/initial-build`; after that, every push to the branch updates it.

**Done:** M01 to M10. **Open:** the list at the end of [REQUIREMENTS.md](REQUIREMENTS.md).

**Latest interface checks:** [Desktop and phone](UI_VERIFICATION.md), with updated screenshots.
