"""Load a validated batch into DuckDB and replace the active snapshot in one transaction."""
import hashlib
import json
import shutil
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

import duckdb
import pyarrow as pa

from .validate import MAX_BYTES, BatchRejected, read_batch

SCHEMA = Path(__file__).with_name("schema.sql")
MARKER = ".campaignlens-store"
MONEY = pa.decimal128(18, 2)
CAMPAIGN_TYPES = pa.schema([("campaign_id", pa.string()), ("name", pa.string()), ("channel", pa.string()),
                            ("objective", pa.string()), ("start_date", pa.date32()), ("end_date", pa.date32())])
PERFORMANCE_TYPES = pa.schema([("date", pa.date32()), ("campaign_id", pa.string()), ("segment", pa.string()),
                               ("impressions", pa.int64()), ("clicks", pa.int64()), ("conversions", pa.int64()),
                               ("spend_inr", MONEY), ("revenue_inr", MONEY)])
MEASURES = ("impressions", "clicks", "conversions", "spend_inr", "revenue_inr")


def utc_now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def sha256(path):
    with open(path, "rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


class Store:
    def __init__(self, root):
        self.root = Path(root)
        self.path = self.root / "campaignlens.duckdb"

    @contextmanager
    def connect(self, write=False):
        connection = duckdb.connect(str(self.path), read_only=not write)
        try:
            yield connection
        finally:
            connection.close()

    def open(self):
        if self.root.exists() and any(self.root.iterdir()) and not (self.root / MARKER).exists():
            raise RuntimeError(f"{self.root} is not empty and is not a CampaignLens store")
        self.root.mkdir(parents=True, exist_ok=True)
        (self.root / MARKER).touch()
        with self.connect(write=True) as db:
            db.execute(SCHEMA.read_text(encoding="utf-8"))
        return self

    def reset(self):
        if self.root.exists():
            if not (self.root / MARKER).exists():
                raise RuntimeError(f"refusing to delete {self.root}: it is not a CampaignLens store")
            shutil.rmtree(self.root)

    def snapshot(self):
        """Details of the active snapshot, or None before the first import."""
        if not self.path.exists():
            return None
        with self.connect() as db:
            cursor = db.execute("SELECT * FROM snapshot")
            row = cursor.fetchone()
            return dict(zip([c[0] for c in cursor.description], row)) if row else None

    def _log(self, result, correlation_id, **detail):
        event = {"time": utc_now(), "operation": "refresh", "actor": "local-analyst", "result": result,
                 "correlation_id": correlation_id, **detail}
        with open(self.root / "events.log", "a", encoding="utf-8") as handle:
            handle.write(json.dumps(event) + "\n")

    def refresh(self, campaigns_path, performance_path):
        """Returns (snapshot_id, changed). A failed refresh leaves the previous snapshot active."""
        self.open()
        correlation_id = uuid.uuid4().hex[:12]
        try:
            result = self._refresh(campaigns_path, performance_path)
        except BatchRejected as exc:
            self._quarantine((campaigns_path, performance_path), exc.errors, correlation_id)
            self._log("quarantined", correlation_id, errors=len(exc.errors))
            raise
        except Exception as exc:
            self._log("failed", correlation_id, error=type(exc).__name__)
            raise
        self._log("ok", correlation_id, snapshot_id=result[0], changed=result[1])
        return result

    def _quarantine(self, paths, errors, correlation_id):
        folder = self.root / "quarantine" / correlation_id
        folder.mkdir(parents=True)
        for name, path in zip(("campaigns.csv", "performance.csv"), paths):
            if Path(path).stat().st_size <= MAX_BYTES:
                shutil.copyfile(path, folder / name)
        (folder / "errors.json").write_text(json.dumps(
            [dict(zip(("file", "line", "field", "message"), e)) for e in errors], indent=2), encoding="utf-8")

    def _refresh(self, campaigns_path, performance_path):
        hashes = [sha256(campaigns_path), sha256(performance_path)]
        identity = "snap_" + hashlib.sha256("".join(hashes).encode()).hexdigest()[:12]
        active = self.snapshot()
        if active and active["snapshot_id"] == identity:
            return identity, False
        with self.connect(write=True) as db:
            channels = dict(db.execute("SELECT campaign_id, channel FROM campaigns").fetchall())
            campaigns, performance = read_batch(campaigns_path, performance_path, channels)
            if hashes != [sha256(campaigns_path), sha256(performance_path)]:
                raise RuntimeError("an input file changed while it was being read")
            db.register("incoming_campaigns", pa.Table.from_pylist(campaigns, CAMPAIGN_TYPES))
            db.register("incoming_performance", pa.Table.from_pylist(performance, PERFORMANCE_TYPES))
            db.execute("CREATE TEMP TABLE staged_campaigns AS SELECT * FROM incoming_campaigns")
            db.execute("CREATE TEMP TABLE staged AS SELECT date AS day, * EXCLUDE (date) FROM incoming_performance")
            totals = db.execute("SELECT count(*), " + ", ".join(f"sum({m})" for m in MEASURES) + " FROM staged").fetchone()
            if totals != (len(performance), *(sum(row[m] for row in performance) for m in MEASURES)):
                raise RuntimeError("staged totals do not match the source file")
            days = [row["date"] for row in performance]
            db.execute("BEGIN")
            try:
                db.execute("CREATE OR REPLACE TABLE campaigns AS SELECT * FROM staged_campaigns")
                db.execute("CREATE OR REPLACE TABLE performance AS SELECT * FROM staged")
                db.execute("DELETE FROM snapshot")
                db.execute("INSERT INTO snapshot VALUES (?, ?, ?, ?, ?, ?, ?)",
                           [identity, utc_now(), min(days), max(days), len(days), *hashes])
                db.execute("COMMIT")
            except BaseException:
                db.execute("ROLLBACK")
                raise
        return identity, True
