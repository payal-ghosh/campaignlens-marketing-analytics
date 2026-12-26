"""Check a campaigns file and a performance file before anything reaches the database."""
import csv
import os
import re
from datetime import date
from decimal import Decimal

MAX_BYTES = 25 * 1024 * 1024
MAX_ROWS = 100_000
MAX_REPORTED_ERRORS = 100


class BatchRejected(ValueError):
    """`errors` holds (file, line, field, message)."""

    def __init__(self, errors):
        self.errors = errors[:MAX_REPORTED_ERRORS]
        super().__init__("\n".join(f"{f} line {n}, {field}: {msg}" for f, n, field, msg in self.errors))


def parse_day(text):
    if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", text):
        raise ValueError("expected an ISO date, YYYY-MM-DD")
    return date.fromisoformat(text)


def parse_text(text):
    if not text.strip() or text != text.strip() or len(text) > 80 or not text.isprintable():
        raise ValueError("expected 1-80 printable characters without surrounding spaces")
    return text


def parse_id(text):
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,39}", text):
        raise ValueError("expected up to 40 letters, digits, hyphens or underscores")
    return text


def parse_count(text):
    if not re.fullmatch(r"[0-9]{1,12}", text):
        raise ValueError("expected a whole number, zero or more")
    return int(text)


def parse_money(text):
    if not re.fullmatch(r"[0-9]{1,12}(\.[0-9]{1,2})?", text):
        raise ValueError("expected rupees, zero or more, with at most two decimals")
    return Decimal(text)


def parse_currency(text):
    if text != "INR":
        raise ValueError("only INR is supported")
    return text


CAMPAIGN = {"campaign_id": parse_id, "name": parse_text, "channel": parse_text, "objective": parse_text,
            "start_date": parse_day, "end_date": parse_day}
PERFORMANCE = {"date": parse_day, "campaign_id": parse_id, "segment": parse_text, "impressions": parse_count,
               "clicks": parse_count, "conversions": parse_count, "spend_inr": parse_money,
               "revenue_inr": parse_money}


def _read(path, label, parsers, optional=None):
    """Yield (line, row) for good rows and collect errors for the rest."""
    parsers = {**parsers, **(optional or {})}
    errors, rows = [], []
    if os.path.getsize(path) > MAX_BYTES:
        raise BatchRejected([(label, 0, "file", "larger than 25 MiB")])
    try:
        with open(path, encoding="utf-8-sig", newline="") as handle:
            reader = csv.reader(handle, strict=True)
            header = next(reader, [])
            missing = [c for c in parsers if c not in header and c not in (optional or {})]
            unknown = [c for c in header if c not in parsers]
            if missing or unknown or len(set(header)) != len(header):
                raise BatchRejected([(label, 1, "header", f"missing {missing}, unexpected {unknown}, "
                                                          "column names must be unique")])
            for count, values in enumerate(reader, 1):
                line = reader.line_num
                if count > MAX_ROWS:
                    raise BatchRejected([(label, line, "file", "more than 100,000 rows")])
                if len(values) != len(header):
                    errors.append((label, line, "row", f"expected {len(header)} fields, found {len(values)}"))
                    continue
                row = {}
                for column, text in zip(header, values):
                    try:
                        row[column] = parsers[column](text)
                    except ValueError as exc:
                        errors.append((label, line, column, str(exc)))
                if len(row) == len(header):
                    rows.append((line, row))
    except UnicodeDecodeError:
        raise BatchRejected([(label, 0, "file", "not valid UTF-8")]) from None
    except csv.Error as exc:
        raise BatchRejected([(label, 0, "file", f"malformed CSV: {exc}")]) from None
    if not rows and not errors:
        errors.append((label, 1, "file", "no data rows"))
    return rows, errors


def read_batch(campaigns_path, performance_path, known_channels=None):
    """Return (campaigns, performance) as lists of dicts, or raise with every problem found."""
    label = "campaigns.csv"
    rows, errors = _read(campaigns_path, label, CAMPAIGN)
    campaigns, first_line = {}, {}
    for line, row in rows:
        identity = row["campaign_id"]
        if identity in campaigns:
            errors.append((label, line, "campaign_id", f"duplicate of line {first_line[identity]}"))
            continue
        if row["start_date"] > row["end_date"]:
            errors.append((label, line, "end_date", "earlier than start_date"))
        if (known_channels or {}).get(identity, row["channel"]) != row["channel"]:
            errors.append((label, line, "channel", f"{identity} already belongs to {known_channels[identity]}"))
        campaigns[identity], first_line[identity] = row, line

    label = "performance.csv"
    rows, more = _read(performance_path, label, PERFORMANCE, {"currency": parse_currency})
    errors += more
    seen = {}
    for line, row in rows:
        key = (row["date"], row["campaign_id"], row["segment"])
        if key in seen:
            errors.append((label, line, "date+campaign_id+segment", f"duplicate of line {seen[key]}"))
        seen.setdefault(key, line)
        campaign = campaigns.get(row["campaign_id"])
        if campaign is None:
            errors.append((label, line, "campaign_id", "not in campaigns.csv"))
        elif not campaign["start_date"] <= row["date"] <= campaign["end_date"]:
            errors.append((label, line, "date", "outside the campaign's dates"))
        if not row["impressions"] >= row["clicks"] >= row["conversions"]:
            errors.append((label, line, "clicks", "expected impressions >= clicks >= conversions"))
    if errors:
        raise BatchRejected(errors)
    return list(campaigns.values()), [row for _, row in rows]
