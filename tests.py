"""
Tests for the Returns Flow project.

1. The data checks (sql/00) find every planted error and nothing else.
2. The dashboard's embedded data gives the same numbers as the SQL queries.
   The calculations below mirror the JavaScript in dashboard_template.html.

Run:  python tests.py
(needs returns.db and dashboard.html: python generate_data.py && python build_dashboard.py)
"""

import csv
import json
import math
import sqlite3
import unittest
from pathlib import Path

import run_sql

BASE_DIR = Path(__file__).parent
SQL_DIR = BASE_DIR / "sql"
DAY = 1440                                 # minutes per day, as in the dashboard
MONTH_END_DAYS = [30, 58, 89, 119, 150, 180]   # last day index of Jan..Jun 2026
TOLERANCE_HOURS = 0.06                     # dashboard stores whole minutes; SQL rounds to 0.1 h


def query(con, name, part=0):
    """Run one SQL file and return its result as a list of dicts."""
    columns, rows = run_sql.run_file(con, SQL_DIR / name)[part]
    return [dict(zip(columns, r)) for r in rows]


def percentile(sorted_values, p):
    """Nearest rank, the same rule as the SQL and the dashboard."""
    return sorted_values[math.ceil(p * len(sorted_values) - 1e-9) - 1]


def load_dashboard_data():
    html = (BASE_DIR / "dashboard.html").read_text(encoding="utf-8")
    start = html.index("const D = ") + len("const D = ")
    end = html.index(";\n", start)
    return json.loads(html[start:end])


class DataChecks(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.con = run_sql.connect()
        with open(BASE_DIR / "data" / "planted_errors.csv", encoding="utf-8") as f:
            cls.planted = {(int(r["return_id"]), r["error_type"], r["step"]) for r in csv.DictReader(f)}
        cls.found = {(r["return_id"], r["error_type"], r["step"]) for r in query(cls.con, "00_data_checks.sql")}

    @classmethod
    def tearDownClass(cls):
        cls.con.close()

    def test_finds_every_planted_error(self):
        missed = self.planted - self.found
        self.assertEqual(missed, set(), f"{len(missed)} planted errors were not found")

    def test_no_false_alarms(self):
        extra = self.found - self.planted
        self.assertEqual(extra, set(), f"{len(extra)} clean scans were flagged as errors")

    def test_view_leaves_out_exactly_the_flagged_returns(self):
        flagged = {rid for (rid,) in self.con.execute("SELECT return_id FROM return_times WHERE has_issue = 1")}
        self.assertEqual(flagged, {rid for rid, _, _ in self.planted})


class DashboardMatchesSql(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.con = run_sql.connect()
        cls.d = load_dashboard_data()
        cls.rows = cls.d["rows"]

    @classmethod
    def tearDownClass(cls):
        cls.con.close()

    def test_every_return_is_counted(self):
        total = self.con.execute("SELECT COUNT(*) FROM returns").fetchone()[0]
        self.assertEqual(sum(map(sum, self.d["returnsAll"])), total)
        self.assertEqual(len(self.rows) + self.d["returnsFlagged"], total)

    def test_step_times(self):
        # same fields as the JS: [merchant, received, checked, decided, finished, ...] in minutes
        gaps = {
            "received -> checked": [(r[2] - r[1]) / 60 for r in self.rows if r[2] is not None],
            "checked -> decided": [(r[3] - r[2]) / 60 for r in self.rows if r[3] is not None],
            "decided -> restocked / written off": [(r[4] - r[3]) / 60 for r in self.rows if r[4] is not None],
            "total: received -> done": [(r[4] - r[1]) / 60 for r in self.rows if r[4] is not None],
        }
        for row in query(self.con, "02_step_times.sql"):
            values = sorted(gaps[row["stage"]])
            with self.subTest(stage=row["stage"]):
                self.assertEqual(len(values), row["returns"])
                self.assertAlmostEqual(percentile(values, 0.5), row["median_hours"], delta=TOLERANCE_HOURS)
                self.assertAlmostEqual(percentile(values, 0.9), row["p90_hours"], delta=TOLERANCE_HOURS)

    def test_backlog_per_day(self):
        days = self.d["days"]
        came, fin, chk = [0] * days, [0] * days, [0] * days
        for r in self.rows:
            came[r[1] // DAY] += 1
            if r[4] is not None:
                fin[r[4] // DAY] += 1
            if r[2] is not None:
                chk[r[2] // DAY] += 1
        backlog = unchecked = 0
        for d, row in enumerate(query(self.con, "03_backlog_per_day.sql")):
            backlog += came[d] - fin[d]
            unchecked += came[d] - chk[d]
            with self.subTest(day=row["day"]):
                self.assertEqual((came[d], fin[d], backlog, unchecked),
                                 (row["came_in"], row["finished"], row["backlog"], row["not_yet_checked"]))

    def test_value_waiting_at_month_end(self):
        groups = ["1: 0-2 days", "2: 3-7 days", "3: 8-14 days", "4: 15+ days"]
        expected = {(r["snapshot_date"], r["age_group"]): r for r in query(self.con, "04_waiting_stock_value.sql")}
        snapshot_dates = sorted({k[0] for k in expected})
        for date, d in zip(snapshot_dates, MONTH_END_DAYS):
            end = (d + 1) * DAY
            got = {g: [0, 0.0] for g in groups}
            for r in self.rows:
                if r[1] < end and (r[4] is None or r[4] >= end):
                    age = (end - r[1]) / DAY
                    g = groups[0 if age < 3 else 1 if age < 8 else 2 if age < 15 else 3]
                    got[g][0] += 1
                    got[g][1] += r[8]
            for g in groups:
                want = expected.get((date, g), {"items": 0, "value_eur": 0})
                with self.subTest(date=date, group=g):
                    self.assertEqual(got[g][0], want["items"])
                    self.assertAlmostEqual(got[g][1], want["value_eur"], delta=1)

    def test_return_rate_per_merchant(self):
        for row in query(self.con, "01_return_rate_and_reasons.sql", part=0):
            m = self.d["merchants"].index(row["merchant_name"])
            rate = 100 * sum(self.d["returnsAll"][m]) / sum(self.d["sales"][m])
            with self.subTest(merchant=row["merchant_name"]):
                self.assertAlmostEqual(rate, row["return_rate_pct"], delta=0.05)


class DelayCauses(unittest.TestCase):

    def test_finds_the_slow_merchants_built_into_the_data(self):
        # Rebuild the merchant list exactly as generate_data.py does (same seed, first use of rng)
        import random
        import generate_data
        merchants = generate_data.make_merchants(random.Random(generate_data.SEED))
        built_slow = {m["merchant_name"] for m in merchants if m["decision_hours"] > 60}

        con = run_sql.connect()
        rows = query(con, "05_delay_causes.sql", part=0)
        con.close()
        # a merchant is a delay cause when it is at least 2x more common among slow returns
        found_slow = {r["cause_value"] for r in rows if r["cause_type"] == "merchant" and r["ratio"] >= 2}
        self.assertEqual(found_slow, built_slow)

    def test_inspection_wait_is_the_biggest_gap_for_slow_returns(self):
        con = run_sql.connect()
        rows = query(con, "05_delay_causes.sql", part=1)
        con.close()
        slow = {r["step"]: r["median_hours"] for r in rows if r["grp"].startswith("slow")}
        self.assertEqual(max(slow, key=slow.get), "received -> checked")


if __name__ == "__main__":
    unittest.main(verbosity=2)
