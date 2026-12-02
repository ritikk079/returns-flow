"""
Build dashboard.html: one self-contained page that opens without a server.

The page gets the clean returns data embedded as JSON and calculates every
number in the browser, so the filters (merchant, month) work offline.
tests.py checks that this embedded data gives the same numbers as the SQL.

Run:  python build_dashboard.py
"""

import json
import sqlite3
from datetime import datetime
from pathlib import Path

BASE_DIR = Path(__file__).parent
DB_PATH = BASE_DIR / "returns.db"
TEMPLATE = BASE_DIR / "dashboard_template.html"
OUTPUT = BASE_DIR / "dashboard.html"

START = datetime(2026, 1, 1)
MONTHS = ["2026-01", "2026-02", "2026-03", "2026-04", "2026-05", "2026-06"]
N_DAYS = 181


def minutes(ts):
    """Minutes since 1 Jan 2026 00:00, or None if the step has not happened."""
    if ts is None:
        return None
    return int((datetime.strptime(ts, "%Y-%m-%d %H:%M:%S") - START).total_seconds() // 60)


def build_data(con):
    merchants = [r[0] for r in con.execute("SELECT merchant_name FROM merchants ORDER BY merchant_id")]
    reasons = [r[0] for r in con.execute("SELECT DISTINCT reason FROM returns ORDER BY reason")]
    conditions = ["new", "opened", "damaged"]
    outcomes = ["restocked", "written_off"]

    # One row per clean return (the ones sql/00 does not flag)
    rows = []
    for r in con.execute("""
            SELECT merchant_id, received_at, checked_at, decided_at, finished_at,
                   reason, condition, outcome, price
            FROM return_times WHERE has_issue = 0 ORDER BY return_id"""):
        rows.append([
            r[0] - 1,
            minutes(r[1]), minutes(r[2]), minutes(r[3]), minutes(r[4]),
            reasons.index(r[5]),
            conditions.index(r[6]),
            outcomes.index(r[7]) if r[7] else None,
            r[8],
        ])

    # Units sold per merchant per month
    sales = [[0] * len(MONTHS) for _ in merchants]
    for m, month, units in con.execute("""
            SELECT p.merchant_id, s.month, SUM(s.units_sold)
            FROM sales s JOIN products p ON p.product_id = s.product_id
            GROUP BY 1, 2"""):
        sales[m - 1][MONTHS.index(month)] = units

    # ALL returns (clean or not) per merchant per month of first scan, for the return rate.
    # A broken scan can sit before 1 Jan; MAX(..., '2026-01') keeps that return in January.
    returns_all = [[0] * len(MONTHS) for _ in merchants]
    for m, month, n in con.execute("""
            SELECT merchant_id, month, COUNT(*) FROM (
                SELECT r.merchant_id, MAX(SUBSTR(MIN(s.scanned_at), 1, 7), '2026-01') AS month
                FROM returns r JOIN scans s ON s.return_id = r.return_id
                GROUP BY r.return_id)
            GROUP BY 1, 2"""):
        if month in MONTHS:
            returns_all[m - 1][MONTHS.index(month)] = n

    returns_flagged = con.execute("SELECT SUM(has_issue) FROM return_times").fetchone()[0]

    return {
        "start": START.strftime("%Y-%m-%d"),
        "days": N_DAYS,
        "months": MONTHS,
        "merchants": merchants,
        "reasons": reasons,
        "conditions": conditions,
        "outcomes": outcomes,
        "rows": rows,
        "sales": sales,
        "returnsAll": returns_all,
        "returnsFlagged": returns_flagged,
    }


def main():
    if not DB_PATH.exists():
        raise SystemExit("returns.db not found. Run: python generate_data.py")
    con = sqlite3.connect(DB_PATH)
    con.executescript((BASE_DIR / "sql" / "setup_views.sql").read_text(encoding="utf-8"))
    data = build_data(con)
    con.close()

    html = TEMPLATE.read_text(encoding="utf-8")
    payload = json.dumps(data, separators=(",", ":"))
    html = html.replace("/*__DATA__*/null", payload)
    OUTPUT.write_text(html, encoding="utf-8")
    print(f"Wrote {OUTPUT.name}: {len(data['rows'])} clean returns embedded, "
          f"{OUTPUT.stat().st_size / 1024:.0f} KB")


if __name__ == "__main__":
    main()
