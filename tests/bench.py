"""C07: 30 warm rounds of the viewer's queries. Run after `python run.py demo`."""
import time

from tests import sys  # noqa: F401  (adds src to the path)
from campaignlens import queries
from campaignlens.cli import default_store
from campaignlens.export import whole_period
from campaignlens.store import Store

store, times = Store(default_store()), []
for _ in range(31):
    start = time.perf_counter()
    filters = whole_period(store.snapshot())
    with store.connect() as db:
        for keys in ((), ("day", "channel"), ("channel",), ("segment",), ("campaign_id", "name"), ("day",)):
            queries.summary(db, filters, *keys)
        queries.compare(db, filters), queries.anomalies(db, filters), queries.missing(db, filters)
    times.append(time.perf_counter() - start)
warm = sorted(times[1:])
print(f"30 warm reads, p95 {warm[28] * 1000:.0f} ms, max {warm[-1] * 1000:.0f} ms")
