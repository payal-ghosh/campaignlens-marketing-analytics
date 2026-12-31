# CampaignLens

[Try CampaignLens](https://payal-campaignlens.streamlit.app) or [watch the CampaignLens demo](https://payal-ghosh.github.io/campaignlens-marketing-analytics/)

CampaignLens compares paid campaigns by channel, campaign and audience segment, and points out days that need a closer look. An analyst loads two CSV files. A viewer filters the figures in a browser or opens the exported report.

**Status:** working local prototype on simulated data only. No advertising account is connected and no result here describes a real campaign. The Power BI version has not been built.

![Viewer with simulated data](docs/screenshots/viewer-1366.png)

## Set up (Windows PowerShell, Python 3.12)

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.lock
```

Installation needs the internet. Everything after it runs offline.

## Try the demo

```powershell
python run.py demo
python run.py view
```

Open http://127.0.0.1:8603. The viewer listens on this computer only and cannot change data.

To see the output without running anything, download the [sample report](docs/sample/report.html) or [workbook](docs/sample/workbook.xlsx).

## Commands

```powershell
python run.py refresh campaigns.csv performance.csv --simulated
python run.py export exports\june --start 2026-06-01 --end 2026-06-29 --channel Search
python run.py reset
```

| File | Columns |
|---|---|
| Campaigns | `campaign_id`, `name`, `channel`, `objective`, `start_date`, `end_date` |
| Performance | `date`, `campaign_id`, `segment`, `impressions`, `clicks`, `conversions`, `spend_inr`, `revenue_inr`, optional `currency` (INR only) |

One bad row rejects the whole batch. The files and a list of problems go to `var/quarantine/`, and the previous figures stay active. `--simulated` is required because every output is labelled as simulated.

An export is a new folder holding the rows and summary as CSV, an Excel workbook, an offline HTML report and one `summary_v1` file per campaign. That last file is what [DraftLane](https://github.com/payal-ghosh/draftlane-marketing-automation) reads. It is left out for a campaign with missing days, and when a segment filter is on.

## Measures

| Measure | Definition |
|---|---|
| CTR | Clicks ÷ impressions |
| CVR | Conversions ÷ clicks |
| CPC | Spend ÷ clicks |
| CPA | Spend ÷ conversions |
| ROAS | Revenue ÷ spend |

Ratios are always the total divided by the total, never an average of daily ratios. A zero denominator shows as "Unavailable". The definitions are in [schema.sql](src/campaignlens/schema.sql) and [queries.py](src/campaignlens/queries.py).

A spend alert means a campaign spent more than twice its mean over the previous seven complete active days. A comparison with the previous period is hidden if either period has missing days.

## Tests

```powershell
python -m unittest
powershell -File tests\check_excel.ps1 docs\sample\workbook.xlsx
```

The second command needs Microsoft Excel. It recalculates the workbook and compares it with the SQL totals. [docs/REQUIREMENTS.md](docs/REQUIREMENTS.md) links each requirement to its test and lists what is unverified.

## Host a public demo

`cloud_app.py` is the entry point for Streamlit Community Cloud. It builds the made-up demo data on the first visit, then shows the same read-only page. Choose this repository, branch `work/initial-build`, file `cloud_app.py` and Python 3.12. It has been tested on this project's own computer, not yet on the service.

## Limitations

- Conversions are attributed at most once per click, and segments are assumed not to overlap.
- Differences between campaigns do not show that one caused more sales.
- A segment missing from every day of a campaign cannot be detected.
- The first paid days after a free period can raise an alert, as the demo shows on 8 and 9 May.

**Latest interface checks:** [Desktop, phone and dark mode](docs/UI_VERIFICATION.md), with updated screenshots.
