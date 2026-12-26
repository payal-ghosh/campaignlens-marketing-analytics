"""Simulated campaigns. No advertising account, person or business is behind these numbers."""
import random
from datetime import date, timedelta
from pathlib import Path

SEED, START, DAYS = 42, date(2026, 5, 1), 60
SPIKE = ("C02", date(2026, 6, 10))
CAMPAIGNS = [
    ("C01", "Lunch search", "Search", "Orders", 0, 59, 4000, 0.045, 0.070, 9.0, 420),
    ("C02", "Dinner search", "Search", "Orders", 0, 59, 3000, 0.050, 0.060, 11.0, 560),
    ("C03", "Festival reels", "Social", "Orders", 15, 45, 9000, 0.016, 0.035, 6.0, 380),
    ("C04", "Neighbourhood stories", "Social", "Awareness", 0, 59, 7000, 0.012, 0.020, 5.0, 350)]
SEGMENTS = {"new": 0.65, "returning": 0.35}
CAMPAIGN_HEADER = "campaign_id,name,channel,objective,start_date,end_date"
HEADER = "date,campaign_id,segment,impressions,clicks,conversions,spend_inr,revenue_inr"


def _write(path, *lines):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")


def generate(folder):
    folder, rng = Path(folder), random.Random(SEED)
    campaigns, rows = [CAMPAIGN_HEADER], [HEADER]
    for code, name, channel, objective, first, last, reach, ctr, cvr, cpc, order in CAMPAIGNS:
        begin, finish = START + timedelta(days=first), START + timedelta(days=last)
        campaigns.append(f"{code},{name},{channel},{objective},{begin},{finish}")
        for n in range(first, last + 1):
            day = START + timedelta(days=n)
            for segment, share in SEGMENTS.items():
                impressions = round(reach * share * rng.uniform(0.8, 1.2))
                clicks = round(impressions * ctr * rng.uniform(0.75, 1.25))
                conversions = sum(rng.random() < cvr for _ in range(clicks))
                cost = cpc * rng.uniform(0.9, 1.1) * (4 if (code, day) == SPIKE else 1)
                if code == "C04" and segment == "returning":
                    conversions = 0
                if code == "C04" and n < 5:
                    cost = 0  # launch week on a free credit
                rows.append(f"{day},{code},{segment},{impressions},{clicks},{conversions},"
                            f"{clicks * cost:.2f},{conversions * order * rng.uniform(0.85, 1.15):.2f}")
    _write(folder / "demo/campaigns.csv", *campaigns)
    _write(folder / "demo/performance.csv", *rows)

    golden = f"{CAMPAIGN_HEADER}", "GOLD,Hand-checked example,Search,Orders,2026-06-01,2026-06-01"
    _write(folder / "golden/campaigns.csv", *golden)
    _write(folder / "golden/performance.csv", HEADER, "2026-06-01,GOLD,all,1000,50,5,500.00,1500.00")
    _write(folder / "invalid/campaigns.csv", *golden)
    _write(folder / "invalid/performance.csv", HEADER,
           "2026-06-01,GOLD,all,1000,50,5,500.00,1500.00", "2026-06-01,ORPHAN,all,10,5,1,5.00,0.00",
           "2026-06-01,GOLD,odd,10,50,5,5.00,0.00", "2026-06-02,GOLD,all,10,5,1,5.00,0.00",
           "2026-06-01,GOLD,all,1000,50,5,500.00,1500.00")
