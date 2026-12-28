"""CSV, Excel, offline HTML and summary_v1 files for one filtered view."""
import csv
import json
import shutil
import uuid
from pathlib import Path

from jinja2 import Environment, FileSystemLoader
from openpyxl import Workbook
from openpyxl.styles import Font

from . import queries
from .queries import RATIOS, TOTALS

LABEL = "SIMULATED DATA"
NAMES = {"impressions": "Impressions", "clicks": "Clicks", "conversions": "Conversions", "spend_inr": "Spend",
         "revenue_inr": "Revenue", "ctr": "CTR", "cvr": "CVR", "cpc": "CPC", "cpa": "CPA", "roas": "ROAS"}
GLOSSARY = {"CTR": "Clicks divided by impressions", "CVR": "Conversions divided by clicks",
            "CPC": "Spend divided by clicks", "CPA": "Spend divided by conversions",
            "ROAS": "Revenue divided by spend",
            "Unavailable": "The denominator is zero, so the ratio has no value"}
DETAIL = ("day", "channel", "campaign_id", "name", "segment", *TOTALS)


class IncompleteData(RuntimeError):
    pass


def show(measure, value):
    """Rounding happens here, at display, and nowhere else."""
    if value is None:
        return "Unavailable"
    if measure in ("ctr", "cvr"):
        return f"{100 * value:.2f}%"
    if measure == "roas":
        return f"{value:.2f}×"
    if measure in ("spend_inr", "revenue_inr", "cpc", "cpa"):
        return f"₹{value:,.2f}"
    return f"{value:,}"


def show_change(measure, value):
    if value is None:
        return "Unavailable"
    return f"{value:+.2f} points" if measure in ("ctr", "cvr") else f"{value:+.2f}%"


def safe_text(value):
    """Stop spreadsheets from executing text cells. Numbers never pass through here."""
    return "'" + value if isinstance(value, str) and value.lstrip()[:1] in ("=", "+", "-", "@") else value


def _write_csv(path, columns, rows, footer):
    with open(path, "w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow([*columns, *footer])
        for row in rows:
            writer.writerow([*(safe_text(row[c]) for c in columns), *footer.values()])


def _workbook(path, rows, groups, total, facts):
    """Totals and ratios are live formulas over the Rows sheet. Check compares them with SQL."""
    book = Workbook()
    about, data, by_campaign, check = (book.active, *(book.create_sheet(n) for n in ("Rows", "Summary", "Check")))
    about.title = "About"

    def put(sheet, row, column, value, style=None):
        cell = sheet.cell(row, column, value)
        if isinstance(value, str) and not isinstance(value, Formula):
            cell.data_type = "s"  # openpyxl would otherwise read "=..." as a formula
        if style:
            cell.number_format = style
        return cell

    def heading(sheet, titles):
        for column, title in enumerate(titles, 1):
            put(sheet, 1, column, title).font = Font(bold=True)
            sheet.column_dimensions[chr(64 + column)].width = 16
        sheet.freeze_panes = "A2"

    for n, (key, value) in enumerate(facts.items(), 1):
        put(about, n, 1, key).font = Font(bold=True)
        put(about, n, 2, value)
    about.column_dimensions["A"].width, about.column_dimensions["B"].width = 20, 60

    heading(data, ["Date", "Channel", "Campaign ID", "Campaign", "Segment", *(NAMES[m] for m in TOTALS)])
    for n, row in enumerate(rows, 2):
        for column, name in enumerate(DETAIL, 1):
            put(data, n, column, row[name], "0.00" if name.endswith("inr") else "yyyy-mm-dd" if name == "day" else None)
    last = len(rows) + 1
    letters = dict(zip(TOTALS, "FGHIJ"))
    ratios = {"ctr": ("clicks", "impressions"), "cvr": ("conversions", "clicks"), "cpc": ("spend_inr", "clicks"),
              "cpa": ("spend_inr", "conversions"), "roas": ("revenue_inr", "spend_inr")}
    styles = {"ctr": "0.00%", "cvr": "0.00%", "cpc": "0.00", "cpa": "0.00", "roas": "0.00",
              "spend_inr": "#,##0.00", "revenue_inr": "#,##0.00"}

    heading(by_campaign, ["Campaign ID", "Campaign", *(NAMES[m] for m in TOTALS + RATIOS)])
    positions = dict(zip(TOTALS, "CDEFG"))
    for n, group in enumerate([*groups, None], 2):
        put(by_campaign, n, 1, group["campaign_id"] if group else "All")
        put(by_campaign, n, 2, group["name"] if group else "")
        for column, measure in enumerate(TOTALS, 3):
            letter = letters[measure]
            formula = (f"=SUMIFS(Rows!{letter}$2:{letter}${last},Rows!$C$2:$C${last},$A{n})" if group
                       else f"=SUM(Rows!{letter}$2:{letter}${last})")
            put(by_campaign, n, column, Formula(formula), styles.get(measure, "#,##0"))
        for column, measure in enumerate(RATIOS, 8):
            top, bottom = (f"{positions[m]}{n}" for m in ratios[measure])
            put(by_campaign, n, column, Formula(f'=IF({bottom}=0,"Unavailable",{top}/{bottom})'), styles[measure])
    totals_row = len(groups) + 2

    heading(check, ["Measure", "SQL", "Excel", "Match"])
    put(check, 2, 1, "Rows")
    put(check, 2, 2, len(rows))
    put(check, 2, 3, Formula(f"=COUNTA(Rows!C2:C{last})"))
    put(check, 2, 4, Formula("=B2=C2"))
    for n, measure in enumerate(TOTALS + RATIOS, 3):
        value = total[measure]
        put(check, n, 1, NAMES[measure])
        put(check, n, 2, "Unavailable" if value is None else value)
        put(check, n, 3, Formula(f"=Summary!{chr(64 + n)}{totals_row}"))
        tolerance = "0.0001" if measure in ("ctr", "cvr") else "0.01"
        put(check, n, 4, Formula(f"=IF(ISNUMBER(B{n}),ABS(B{n}-C{n})<{tolerance},B{n}=C{n})"))
    book.save(path)


class Formula(str):
    """Marks text that is meant to be calculated."""


def _chart(db, filters):
    """Daily spend for each channel, as coordinates for the report's SVG."""
    daily = queries.summary(db, filters, "day", "channel")
    days = (filters.end - filters.start).days
    top = max((float(r["spend_inr"]) for r in daily), default=0) or 1
    lines = {}
    for row in daily:
        x = 60 + 720 * ((row["day"] - filters.start).days / days if days else 0.5)
        y = 220 - 200 * float(row["spend_inr"]) / top
        lines.setdefault(row["channel"], []).append(
            {"x": round(x, 1), "y": round(y, 1), "day": row["day"], "spend": show("spend_inr", row["spend_inr"])})
    return {"lines": lines, "top": show("spend_inr", top)}


def report_html(db, snapshot, filters, facts):
    env = Environment(loader=FileSystemLoader(Path(__file__).with_name("templates")), autoescape=True)
    env.filters["show"], env.filters["change"] = (lambda v, m: show(m, v)), (lambda v, m: show_change(m, v))
    return env.get_template("report.html").render(
        facts=facts, filters=filters, names=NAMES, totals=TOTALS, ratios=RATIOS, glossary=GLOSSARY,
        total=queries.summary(db, filters), comparison=queries.compare(db, filters), chart=_chart(db, filters),
        channels=queries.summary(db, filters, "channel"), segments=queries.summary(db, filters, "segment"),
        campaigns=queries.summary(db, filters, "campaign_id", "name", "channel"),
        anomalies=queries.anomalies(db, filters), missing=queries.missing(db, filters))


def summary_v1(db, snapshot, filters, campaign_id):
    """The aggregate feed for the drafting tool. Totals only: the reader recomputes ratios."""
    scope = queries.Filters(filters.start, filters.end, None, campaign_id)
    if queries.missing(db, scope):
        raise IncompleteData(f"{campaign_id} has active days without data in this period")
    total = queries.summary(db, scope)
    if not total["rows"]:
        raise IncompleteData(f"{campaign_id} has no data in this period")
    return {"schema_version": 1, "snapshot_id": snapshot["snapshot_id"], "simulated": True,
            "period_start": str(filters.start), "period_end": str(filters.end), "campaign_id": campaign_id,
            "currency": "INR", "impressions": total["impressions"], "clicks": total["clicks"],
            "conversions": total["conversions"], "spend_inr": f"{total['spend_inr']:.2f}",
            "revenue_inr": f"{total['revenue_inr']:.2f}"}


def describe(snapshot, filters):
    return {"Data": LABEL, "Snapshot": snapshot["snapshot_id"], "Last refresh": snapshot["loaded_at"],
            "Period": f"{filters.start} to {filters.end}", "Channel": filters.channel or "All",
            "Campaign": filters.campaign_id or "All", "Segment": filters.segment or "All"}


def export(store, filters, folder):
    """Write every format to a new folder. A failure leaves nothing half-written behind."""
    folder = Path(folder)
    if folder.exists():
        raise RuntimeError(f"{folder} already exists; choose a new folder")
    staging = folder.with_name(f".{folder.name}-{uuid.uuid4().hex}")
    staging.mkdir(parents=True)
    skipped = []
    try:
        with store.connect() as db:  # an open reader keeps a refresh from swapping the data midway
            snapshot = store.snapshot()
            rows = queries.detail(db, filters)
            if not rows:
                raise RuntimeError("no rows match these filters")
            facts, total = describe(snapshot, filters), queries.summary(db, filters)
            footer = {"period": facts["Period"], "snapshot_id": snapshot["snapshot_id"], "data": LABEL}
            groups = queries.summary(db, filters, "campaign_id", "name")
            _write_csv(staging / "rows.csv", DETAIL, rows, footer)
            _write_csv(staging / "summary.csv", ("campaign_id", "name", "rows", *TOTALS, *RATIOS),
                       [*groups, {"campaign_id": "All", "name": "", **total}], footer)
            _workbook(staging / "workbook.xlsx", rows, groups, total, facts)
            (staging / "report.html").write_text(report_html(db, snapshot, filters, facts), encoding="utf-8")
            if filters.segment is None:  # the feed has no segment field, so a partial total would mislead
                (staging / "summary_v1").mkdir()
                for group in groups:
                    try:
                        feed = summary_v1(db, snapshot, filters, group["campaign_id"])
                    except IncompleteData as exc:
                        skipped.append(str(exc))
                        continue
                    (staging / "summary_v1" / f"{group['campaign_id']}.json").write_text(
                        json.dumps(feed, indent=2) + "\n", encoding="utf-8")
        staging.rename(folder)
    finally:
        shutil.rmtree(staging, ignore_errors=True)
    return skipped


def whole_period(snapshot, **choices):
    """Filters covering every day in the snapshot unless dates are given."""
    start, end = choices.pop("start", None), choices.pop("end", None)
    return queries.Filters(start or snapshot["first_day"], end or snapshot["last_day"], **choices)
