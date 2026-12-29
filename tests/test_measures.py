"""M03 to M10 on small hand-made snapshots and the simulated demo."""
import csv
import json
import os
import re
import tempfile
import unittest
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

from openpyxl import load_workbook
from streamlit.testing.v1 import AppTest

from campaignlens import fixtures, queries
from campaignlens.export import export, safe_text, show, whole_period
from campaignlens.queries import TOTALS, Filters
from campaignlens.store import Store

ROOT = Path(__file__).resolve().parents[1]
DAY = date(2026, 6, 1)


class MeasureTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.dir = Path(folder.name)

    def load(self, rows, campaigns=("A,Alpha,Search,Orders,2026-06-01,2026-06-30",)):
        """Rows are (day number, campaign, segment, impressions, clicks, conversions, spend, revenue)."""
        lines = [",".join(map(str, (DAY + timedelta(days=r[0] - 1), *r[1:]))) for r in rows]
        (self.dir / "c.csv").write_text("\n".join([fixtures.CAMPAIGN_HEADER, *campaigns]), encoding="utf-8")
        (self.dir / "p.csv").write_text("\n".join([fixtures.HEADER, *lines]), encoding="utf-8")
        store = Store(self.dir / "store")
        store.refresh(self.dir / "c.csv", self.dir / "p.csv")
        return store

    def ask(self, store, question, first=1, last=30, *args, **choices):
        with store.connect() as db:
            return question(db, Filters(DAY + timedelta(days=first - 1), DAY + timedelta(days=last - 1), **choices), *args)

    def test_M03_golden_row(self):
        store = Store(self.dir / "store")
        store.refresh(ROOT / "fixtures/golden/campaigns.csv", ROOT / "fixtures/golden/performance.csv")
        row = self.ask(store, queries.summary)
        self.assertEqual({m: show(m, row[m]) for m in queries.RATIOS},
                         {"ctr": "5.00%", "cvr": "10.00%", "cpc": "₹10.00", "cpa": "₹100.00", "roas": "3.00×"})

    def test_M04_zero_denominators_and_real_zeros(self):
        store = self.load([(1, "A", "x", 100, 10, 0, 50, 0), (2, "A", "x", 100, 0, 0, 0, 0)])
        first, second = (self.ask(store, queries.summary, n, n) for n in (1, 2))
        self.assertEqual((show("cvr", first["cvr"]), show("cpa", first["cpa"])), ("0.00%", "Unavailable"))
        self.assertEqual((show("ctr", second["ctr"]), show("roas", second["roas"])), ("0.00%", "Unavailable"))

    def test_M05_filters_intersect(self):
        store = self.load([(1, "A", "x", 100, 10, 1, 5, 9), (1, "A", "y", 100, 10, 1, 5, 9), (2, "B", "x", 100, 10, 1, 5, 9)],
                          ("A,Alpha,Search,Orders,2026-06-01,2026-06-30", "B,Beta,Social,Orders,2026-06-01,2026-06-30"))
        self.assertEqual(self.ask(store, queries.summary)["rows"], 3)
        self.assertEqual(self.ask(store, queries.summary, channel="Search", segment="y")["rows"], 1)
        self.assertEqual(self.ask(store, queries.summary, 1, 1, channel="Search", campaign_id="B")["rows"], 0)

    def test_M06_previous_period_and_change(self):
        rows = [(n, "A", "x", 1000, 50 if n > 7 else 40, 0, 20 if n > 7 else 10, 0) for n in range(1, 15)]
        got = self.ask(self.load(rows), queries.compare, 8, 14)
        self.assertEqual((got["period"].start, got["period"].end), (date(2026, 6, 1), date(2026, 6, 7)))
        self.assertEqual(got["changes"]["spend_inr"], 100)
        self.assertAlmostEqual(got["changes"]["ctr"], 1)  # 4% to 5% is one point
        self.assertIsNone(got["changes"]["revenue_inr"])  # previous value is zero

    def test_M06_gap_or_short_history_hides_the_change(self):
        store = self.load([(n, "A", "x", 100, 10, 1, 10, 0) for n in range(1, 15) if n != 3])
        self.assertIn("no data", self.ask(store, queries.compare, 8, 14)["reason"])
        self.assertEqual([m["day"] for m in self.ask(store, queries.missing)], [date(2026, 6, 3)])
        self.assertIn("does not cover", self.ask(store, queries.compare, 5, 14)["reason"])

    def test_M07_rollup_is_weighted(self):
        store = self.load([(1, "A", "x", 100, 10, 0, 0, 0), (1, "A", "y", 900, 9, 0, 0, 0)])
        self.assertEqual(show("ctr", self.ask(store, queries.summary)["ctr"]), "1.90%")

    def test_M08_spend_alert_threshold(self):
        for spend, expected in (("200.00", 0), ("200.01", 1), ("201", 1)):
            store = self.load([(n, "A", "x", 10, 1, 0, 100, 0) for n in range(1, 8)] + [(8, "A", "x", 10, 1, 0, spend, 0)])
            found = self.ask(store, queries.anomalies)
            self.assertEqual(len(found), expected, spend)
        self.assertEqual((found[0]["day"], found[0]["threshold_inr"]), (date(2026, 6, 8), Decimal("200.00")))

    def test_M08_needs_seven_complete_days_with_spend(self):
        store = self.load([(n, "A", "x", 10, 1, 0, 100, 0) for n in range(1, 7)] + [(7, "A", "x", 10, 1, 0, 900, 0)])
        self.assertEqual(self.ask(store, queries.anomalies), [])
        store = self.load([(n, "A", "x", 10, 1, 0, 0, 0) for n in range(1, 8)] + [(8, "A", "x", 10, 1, 0, 900, 0)])
        self.assertEqual(self.ask(store, queries.anomalies), [])

    def test_M10_feed_refuses_incomplete_periods(self):
        store = self.load([(n, "A", "x", 100, 10, 1, 10, 0) for n in (1, 2, 4)])
        skipped = export(store, whole_period(store.snapshot()), self.dir / "out")
        self.assertEqual(len(skipped), 1)
        self.assertEqual(list((self.dir / "out/summary_v1").iterdir()), [])

    def test_C04_formula_text_stays_text(self):
        store = self.load([(1, "A", "=1+1", 100, 10, 1, 5, 9)], ("A,=2+2,Search,Orders,2026-06-01,2026-06-30",))
        export(store, whole_period(store.snapshot()), self.dir / "out")
        cell = load_workbook(self.dir / "out/workbook.xlsx")["Rows"]["E2"]
        self.assertEqual((cell.value, cell.data_type), ("=1+1", "s"))
        self.assertIn("'=1+1", (self.dir / "out/rows.csv").read_text(encoding="utf-8-sig"))
        self.assertEqual(safe_text(Decimal("-5")), Decimal("-5"))


class DemoTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        folder = tempfile.TemporaryDirectory()
        cls.addClassCleanup(folder.cleanup)
        cls.dir = Path(folder.name)
        cls.store = Store(cls.dir / "store")
        cls.store.refresh(ROOT / "fixtures/demo/campaigns.csv", ROOT / "fixtures/demo/performance.csv")
        cls.filters = Filters(date(2026, 6, 8), date(2026, 6, 14))
        export(cls.store, cls.filters, cls.dir / "out")

    def app(self, store=None):
        with patch.dict(os.environ, {"CAMPAIGNLENS_STORE": str((store or self.store).root)}):
            return AppTest.from_file(str(ROOT / "app.py"), default_timeout=30).run()

    def test_M09_every_output_agrees_with_sql(self):
        with self.store.connect() as db:
            total = queries.summary(db, self.filters)
        with open(self.dir / "out/rows.csv", encoding="utf-8-sig", newline="") as handle:
            rows = list(csv.DictReader(handle))
        self.assertEqual(len(rows), total["rows"])
        sheet = load_workbook(self.dir / "out/workbook.xlsx")["Rows"]
        report = dict(re.findall(r'data-measure="(\w+)" data-value="([^"]+)"', (self.dir / "out/report.html").read_text("utf-8")))
        for column, measure in enumerate(TOTALS, 6):
            self.assertEqual(sum(Decimal(r[measure]) for r in rows), total[measure])
            excel = sum(Decimal(str(row[column - 1])) for row in sheet.iter_rows(min_row=2, values_only=True))
            self.assertEqual(excel, total[measure])
        self.assertEqual(Decimal(report["spend_inr"]), total["spend_inr"])
        self.assertAlmostEqual(float(report["ctr"]), total["ctr"], places=6)
        self.assertEqual({r["data"] for r in rows}, {"SIMULATED DATA"})
        self.assertEqual({r["snapshot_id"] for r in rows}, {self.store.snapshot()["snapshot_id"]})

    def test_M10_feed_has_only_the_agreed_fields(self):
        feeds = [json.loads(p.read_text()) for p in sorted((self.dir / "out/summary_v1").glob("*.json"))]
        self.assertEqual([f["campaign_id"] for f in feeds], ["C01", "C02", "C03", "C04"])
        self.assertEqual(set(feeds[0]), {"schema_version", "snapshot_id", "simulated", "period_start", "period_end",
                                         "campaign_id", "currency", *TOTALS})
        self.assertRegex(feeds[0]["spend_inr"], r"^\d+\.\d\d$")

    def test_M08_planted_spike_is_found(self):
        with self.store.connect() as db:
            self.assertEqual([a["campaign_id"] for a in queries.anomalies(db, self.filters)], ["C02"])

    def test_report_works_offline(self):
        html = (self.dir / "out/report.html").read_text("utf-8")
        self.assertNotRegex(html, r'(src|href)=|<script|@import|url\(')

    def test_M05_viewer_states(self):
        app = self.app()
        self.assertFalse(app.exception)
        self.assertEqual(app.metric[0].value, "₹244,912.42")
        app.selectbox(key="channel").select("Social").run()
        app.selectbox(key="campaign").select("C01").run()
        self.assertEqual(len(app.metric), 0)
        self.assertIn("No data matches", app.warning[0].value)
        app.button[0].click().run()
        self.assertEqual(app.metric[0].value, "₹244,912.42")
        for key in ("channel", "campaign", "segment"):
            self.assertEqual(app.selectbox(key=key).value, "All")
        self.assertEqual(app.date_input(key="period").value, (date(2026, 5, 1), date(2026, 6, 29)))
        self.assertIn("No data has been loaded", self.app(Store(self.dir / "none")).info[0].value)
        broken = Store(self.dir / "broken")
        broken.root.mkdir()
        broken.path.write_text("not a database")
        self.assertIn("could not be read", self.app(broken).error[0].value)


if __name__ == "__main__":
    unittest.main()
