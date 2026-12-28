"""M01, M02 and shared import rules."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from campaignlens import fixtures, queries, validate
from campaignlens.store import Store
from campaignlens.validate import BatchRejected, read_batch

ROOT = Path(__file__).resolve().parents[1]
DEMO, GOLDEN, INVALID = (ROOT / "fixtures" / name for name in ("demo", "golden", "invalid"))


def files(folder):
    return folder / "campaigns.csv", folder / "performance.csv"


class StoreTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.dir = Path(folder.name)
        self.store = Store(self.dir / "store")

    def write(self, *rows, header=fixtures.HEADER):
        path = self.dir / "performance.csv"
        path.write_text("\n".join([header, *rows]) + "\n", encoding="utf-8")
        return GOLDEN / "campaigns.csv", path

    def test_M01_every_bad_line_is_named(self):
        with self.assertRaises(BatchRejected) as caught:
            read_batch(*files(INVALID))
        self.assertEqual([e[1] for e in caught.exception.errors], [3, 4, 5, 6])
        self.assertIn("duplicate of line 2", caught.exception.errors[3][3])

    def test_M01_bad_values(self):
        good = ["2026-06-01", "GOLD", "all", "10", "5", "1", "5.00", "9.00"]
        for column, value in ((0, "2026-06-31"), (3, "-1"), (3, "1.5"), (6, "nan"), (6, "inf"), (6, "-5"),
                              (6, "1.234"), (7, "1e3"), (2, "")):
            row = good.copy()
            row[column] = value
            with self.subTest(value), self.assertRaises(BatchRejected) as caught:
                read_batch(*self.write(",".join(row)))
            self.assertEqual(caught.exception.errors[0][1], 2)
        with self.assertRaises(BatchRejected):
            read_batch(*self.write(",".join(good) + ",USD", header=fixtures.HEADER + ",currency"))
        read_batch(*self.write(",".join(good) + ",INR", header=fixtures.HEADER + ",currency"))

    def test_M01_campaign_cannot_change_channel(self):
        self.store.refresh(*files(DEMO))
        text = (DEMO / "campaigns.csv").read_text(encoding="utf-8").replace("Lunch search,Search", "Lunch search,Social")
        changed = self.dir / "campaigns.csv"
        changed.write_text(text, encoding="utf-8")
        with self.assertRaisesRegex(BatchRejected, "already belongs to Search"):
            self.store.refresh(changed, DEMO / "performance.csv")

    def test_M02_repeat_is_a_no_op_and_bad_refresh_keeps_the_report(self):
        identity, changed = self.store.refresh(*files(DEMO))
        self.assertTrue(changed)
        self.assertEqual(self.store.refresh(*files(DEMO)), (identity, False))
        with self.assertRaises(BatchRejected):
            self.store.refresh(*files(INVALID))
        self.assertEqual(self.store.snapshot()["snapshot_id"], identity)
        with self.store.connect() as db:
            self.assertEqual(db.execute("SELECT count(*) FROM performance").fetchone()[0], 422)
        self.assertEqual(len(list(self.store.root.glob("quarantine/*/errors.json"))), 1)

    def test_M02_reconciliation_or_write_failure_rolls_back(self):
        identity, _ = self.store.refresh(*files(DEMO))
        real = validate.read_batch

        def short(*args):
            campaigns, rows = real(*args)
            return campaigns, SkewedList(rows)

        class SkewedList(list):
            def __len__(self):  # the staged count will no longer agree
                return super().__len__() + 1

        with patch("campaignlens.store.read_batch", short), self.assertRaisesRegex(RuntimeError, "do not match"):
            self.store.refresh(*files(GOLDEN))
        # The first call to the clock is inside the transaction, after both tables were replaced.
        with patch("campaignlens.store.utc_now", side_effect=[OSError("disk unavailable"), "later"]):
            with self.assertRaises(OSError):
                self.store.refresh(*files(GOLDEN))
        self.assertEqual(self.store.snapshot()["snapshot_id"], identity)
        with self.store.connect() as db:
            self.assertEqual(db.execute("SELECT count(*) FROM campaigns").fetchone()[0], 4)

    def test_C03_size_and_row_limits(self):
        row = "2026-06-01,GOLD,s{},10,5,1,5.00,9.00"
        with patch.object(validate, "MAX_ROWS", 2), self.assertRaisesRegex(BatchRejected, "more than"):
            read_batch(*self.write(*(row.format(n) for n in range(3))))
        with patch.object(validate, "MAX_BYTES", 10), self.assertRaisesRegex(BatchRejected, "larger than"):
            read_batch(*files(GOLDEN))

    def test_C01_reset_only_deletes_its_own_store(self):
        (self.dir / "keep.txt").write_text("mine")
        with self.assertRaises(RuntimeError):
            Store(self.dir).reset()
        self.store.refresh(*files(GOLDEN))
        self.store.reset()
        self.assertFalse(self.store.root.exists())

    def test_C04_unicode_survives(self):
        self.store.refresh(*self.write("2026-06-01,GOLD,নতুন,10,5,1,5.00,9.00"))
        with self.store.connect() as db:
            snapshot = self.store.snapshot()
            rows = queries.detail(db, queries.Filters(snapshot["first_day"], snapshot["last_day"]))
        self.assertEqual(rows[0]["segment"], "নতুন")

    def test_C08_committed_fixtures_match_the_generator(self):
        fixtures.generate(self.dir / "again")
        for path in (self.dir / "again").rglob("*.csv"):
            twin = ROOT / "fixtures" / path.relative_to(self.dir / "again")
            self.assertEqual(path.read_bytes(), twin.read_bytes(), twin)


if __name__ == "__main__":
    unittest.main()
