"""Questions the report asks. SQL does the arithmetic; Python only binds filters."""
from dataclasses import dataclass
from datetime import date, timedelta

TOTALS = ("impressions", "clicks", "conversions", "spend_inr", "revenue_inr")
RATIOS = ("ctr", "cvr", "cpc", "cpa", "roas")
# Always a ratio of sums, never an average of daily ratios.
MEASURES = """count(*) AS "rows", sum(impressions) AS impressions, sum(clicks) AS clicks,
    sum(conversions) AS conversions, sum(spend_inr) AS spend_inr, sum(revenue_inr) AS revenue_inr,
    ratio(sum(clicks), sum(impressions)) AS ctr, ratio(sum(conversions), sum(clicks)) AS cvr,
    ratio(sum(spend_inr), sum(clicks)) AS cpc, ratio(sum(spend_inr), sum(conversions)) AS cpa,
    ratio(sum(revenue_inr), sum(spend_inr)) AS roas"""


@dataclass(frozen=True)
class Filters:
    """Inclusive dates. None means every value."""
    start: date
    end: date
    channel: str | None = None
    campaign_id: str | None = None
    segment: str | None = None

    def __post_init__(self):
        if self.start > self.end:
            raise ValueError("the start date is after the end date")

    def where(self, *columns):
        clauses, values = ["day BETWEEN ? AND ?"], [self.start, self.end]
        for column in columns:
            if getattr(self, column) is not None:
                clauses.append(f"{column} = ?")
                values.append(getattr(self, column))
        return " AND ".join(clauses), values

    def previous(self):
        """The period of equal length that ends the day before this one starts."""
        length = self.end - self.start + timedelta(days=1)
        return Filters(self.start - length, self.start - timedelta(days=1),
                       self.channel, self.campaign_id, self.segment)


EVERY = ("channel", "campaign_id", "segment")


def _rows(db, sql, values=()):
    cursor = db.execute(sql, values)
    names = [c[0] for c in cursor.description]
    return [dict(zip(names, row)) for row in cursor.fetchall()]


def summary(db, filters, *group_by):
    """One row of totals and ratios, or one row for each group."""
    assert set(group_by) <= {"day", "channel", "campaign_id", "name", "segment"}
    where, values = filters.where(*EVERY)
    keys = ", ".join(group_by)
    sql = f"SELECT {keys + ', ' if keys else ''}{MEASURES} FROM performance_detail WHERE {where}"
    rows = _rows(db, sql + (f" GROUP BY {keys} ORDER BY {keys}" if keys else ""), values)
    return rows if keys else rows[0]


def detail(db, filters):
    where, values = filters.where(*EVERY)
    return _rows(db, f"SELECT * FROM performance_detail WHERE {where} ORDER BY day, campaign_id, segment", values)


def missing(db, filters):
    where, values = filters.where(*EVERY)
    return _rows(db, f"SELECT day, campaign_id, segment FROM missing_days WHERE {where}"
                     " ORDER BY day, campaign_id, segment", values)


def anomalies(db, filters):
    """Judged on the whole campaign's daily spend, so a segment filter does not apply."""
    where, values = filters.where("channel", "campaign_id")
    return _rows(db, f"SELECT * FROM spend_anomalies WHERE {where} ORDER BY day, campaign_id", values)


def compare(db, filters):
    """Change since the previous period, or the reason there is none to show."""
    before = filters.previous()
    first, last = db.execute("SELECT first_day, last_day FROM snapshot").fetchone()
    if before.start < first or filters.end > last:
        return {"period": before, "reason": "The data does not cover both periods.", "changes": {}}
    if missing(db, filters) or missing(db, before):
        return {"period": before, "reason": "Some active days have no data.", "changes": {}}
    now, then = summary(db, filters), summary(db, before)
    changes = {}
    for name in TOTALS + RATIOS:
        a, b = now[name], then[name]
        if a is None or b is None:
            changes[name] = None
        elif name in ("ctr", "cvr"):
            changes[name] = 100 * (a - b)  # percentage points
        else:
            changes[name] = float(100 * (a - b) / b) if b else None  # percent
    return {"period": before, "reason": None, "changes": changes}
