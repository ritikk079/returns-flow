"""
Generate synthetic returns data for the Returns Flow project.

All data is made up. Nothing here describes a real company.

Output:
  returns.db                  SQLite database with 4 tables
  data/planted_errors.csv     every error we put in on purpose (the answer key)

Run:  python generate_data.py
The seed is fixed, so every run gives exactly the same data.
"""

import csv
import random
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path

SEED = 42
N_MERCHANTS = 20
N_PRODUCTS = 400
N_RETURNS = 12_000
START = datetime(2026, 1, 1)
END = datetime(2026, 7, 1)          # data stops here; later events have not happened yet
N_DAYS = (END - START).days         # 181 days

# Sales weeks: returns pile up 1 to 3 weeks after these dates
SALE_WEEKS = [datetime(2026, 3, 9), datetime(2026, 5, 25)]

# How many returns the inspection team can check per day (Sunday closed)
CHECK_CAPACITY = 85

# The order every return should move through
STEPS = ["received", "checked", "decided", "restocked_or_written_off"]

CATEGORIES = {
    # category: (min price, max price, return rate)
    "fashion":     (15, 120, 0.30),
    "shoes":       (30, 160, 0.25),
    "electronics": (40, 600, 0.08),
    "home":        (10, 200, 0.06),
    "beauty":      (5,  60,  0.04),
    "sports":      (20, 250, 0.10),
}

# reason: chance the item comes back new / opened / damaged
REASONS = {
    "size_or_fit":         (0.75, 0.25, 0.00),
    "changed_mind":        (0.80, 0.20, 0.00),
    "not_as_described":    (0.40, 0.55, 0.05),
    "damaged_in_transit":  (0.00, 0.10, 0.90),
    "defective":           (0.00, 0.30, 0.70),
    "wrong_item_sent":     (0.90, 0.10, 0.00),
}

# How common each reason is per category (same order as REASONS).
# Size only matters for things you wear; electronics break more often.
REASON_WEIGHTS = {
    "fashion":     (50, 20, 15,  5,  3,  7),
    "shoes":       (55, 15, 12,  5,  6,  7),
    "electronics": ( 0, 25, 15, 20, 32,  8),
    "home":        ( 5, 25, 25, 30,  8,  7),
    "beauty":      ( 0, 35, 25, 20, 10, 10),
    "sports":      (30, 25, 15, 10, 12,  8),
}

# condition: chance the item can be sold again
RESTOCK_CHANCE = {"new": 0.97, "opened": 0.80, "damaged": 0.15}

BASE_DIR = Path(__file__).parent
DB_PATH = BASE_DIR / "returns.db"
ERRORS_PATH = BASE_DIR / "data" / "planted_errors.csv"


def fmt(ts):
    """Timestamp as text that SQLite date functions understand."""
    return ts.strftime("%Y-%m-%d %H:%M:%S")


# ---------------------------------------------------------------- merchants
def make_merchants(rng):
    merchants = []
    slow_ids = set(rng.sample(range(1, N_MERCHANTS + 1), 4))   # 4 slow merchants
    for m in range(1, N_MERCHANTS + 1):
        merchants.append({
            "merchant_id": m,
            "merchant_name": f"Merchant {m:02d}",
            "main_category": rng.choice(list(CATEGORIES)),
            # hours a merchant needs to decide what happens to a return
            "decision_hours": rng.uniform(90, 160) if m in slow_ids else rng.uniform(8, 30),
        })
    return merchants


# ---------------------------------------------------------------- products and sales
def make_products(rng, merchants):
    products = []
    for p in range(1, N_PRODUCTS + 1):
        merchant = rng.choice(merchants)
        # 70% of a merchant's products are in its main category
        if rng.random() < 0.7:
            category = merchant["main_category"]
        else:
            category = rng.choice(list(CATEGORIES))
        low, high, _ = CATEGORIES[category]
        products.append({
            "product_id": p,
            "merchant_id": merchant["merchant_id"],
            "category": category,
            "price": round(rng.uniform(low, high), 2),
            "popularity": rng.lognormvariate(0, 0.8),   # some products sell much more
        })
    return products


def make_sales(rng, products):
    """Units sold per product per month. Sale months (March, May) sell more."""
    months = [f"2026-{m:02d}" for m in range(1, 7)]
    month_boost = {"2026-03": 1.6, "2026-05": 1.6}

    raw = {}
    for p in products:
        for month in months:
            raw[(p["product_id"], month)] = p["popularity"] * month_boost.get(month, 1.0) * rng.uniform(0.8, 1.2)

    # Scale so that the expected number of returns is N_RETURNS
    rate = {p["product_id"]: CATEGORIES[p["category"]][2] for p in products}
    expected = sum(v * rate[pid] for (pid, _), v in raw.items())
    scale = N_RETURNS / expected

    sales = []
    for (pid, month), v in raw.items():
        sales.append({"product_id": pid, "month": month, "units_sold": max(1, round(v * scale))})
    return sales


# ---------------------------------------------------------------- when returns arrive
def day_weights():
    """How busy each day is. Higher weight = more returns arrive that day."""
    weights = []
    for d in range(N_DAYS):
        day = START + timedelta(days=d)
        w = 1.0
        if day.weekday() == 6:              # Sunday: almost no deliveries
            w = 0.1
        if d < 21:                          # January: returns from the holidays
            w *= 1.6
        for sale in SALE_WEEKS:
            days_after = (day - sale).days
            if 7 <= days_after <= 24:       # peak 1 to 3 weeks after a sale week
                w *= 1.9
        weights.append(w)
    return weights


# ---------------------------------------------------------------- returns and scans
def make_returns(rng, products, sales, merchants):
    units = {}
    for s in sales:
        units[s["product_id"]] = units.get(s["product_id"], 0) + s["units_sold"]
    product_weights = [units[p["product_id"]] * CATEGORIES[p["category"]][2] for p in products]
    merchant_by_id = {m["merchant_id"]: m for m in merchants}

    chosen_products = rng.choices(products, weights=product_weights, k=N_RETURNS)
    arrival_days = rng.choices(range(N_DAYS), weights=day_weights(), k=N_RETURNS)

    reason_names = list(REASONS)

    returns = []
    for i, (product, d) in enumerate(zip(chosen_products, arrival_days), start=1):
        reason = rng.choices(reason_names, weights=REASON_WEIGHTS[product["category"]])[0]
        condition = rng.choices(["new", "opened", "damaged"], weights=REASONS[reason])[0]
        received_at = START + timedelta(days=d, hours=rng.uniform(6, 22))
        returns.append({
            "return_id": i,
            "product_id": product["product_id"],
            "merchant_id": product["merchant_id"],
            "reason": reason,
            "condition": condition,
            "received_at": received_at,
            "decision_hours": merchant_by_id[product["merchant_id"]]["decision_hours"],
        })
    returns.sort(key=lambda r: r["received_at"])
    return returns


def assign_check_times(rng, returns):
    """
    The inspection team checks returns first in, first out,
    at most CHECK_CAPACITY per day, closed on Sunday.
    When more arrive than they can check, a backlog builds up.
    """
    queue = []
    next_arrival = 0
    day = START
    while day < END + timedelta(days=60):        # keep going past END so the queue empties
        day_end = day + timedelta(days=1)
        while next_arrival < len(returns) and returns[next_arrival]["received_at"] < day_end:
            queue.append(returns[next_arrival])
            next_arrival += 1
        if day.weekday() != 6:
            for r in queue[:CHECK_CAPACITY]:
                start_of_work = max(r["received_at"], day + timedelta(hours=6))
                r["checked_at"] = start_of_work + timedelta(hours=rng.uniform(0.5, 10))
            queue = queue[CHECK_CAPACITY:]
        day = day_end


def make_scans(rng, returns):
    scans = []
    for r in returns:
        r["outcome"] = "restocked" if rng.random() < RESTOCK_CHANCE[r["condition"]] else "written_off"

        # Merchant decision time varies around the merchant's typical speed
        decided_at = r["checked_at"] + timedelta(hours=r["decision_hours"] * rng.lognormvariate(0, 0.4))
        if r["condition"] == "damaged":
            decided_at += timedelta(hours=12)        # damaged items need photos first
        finished_at = decided_at + timedelta(hours=rng.uniform(2, 36))

        times = {
            "received": r["received_at"],
            "checked": r["checked_at"],
            "decided": decided_at,
            "restocked_or_written_off": finished_at,
        }
        for step in STEPS:
            if times[step] < END:                    # events after END have not happened yet
                scans.append({"return_id": r["return_id"], "step": step, "scanned_at": times[step]})

        if finished_at >= END:
            r["outcome"] = None                      # still in progress when data stops
    return scans


# ---------------------------------------------------------------- planted errors
def plant_errors(rng, scans):
    """
    Break some scans on purpose so the data checks (sql/00) have something to find.
    Each broken return gets exactly one error. The answer key is written to a CSV.
    """
    by_return = {}
    for s in scans:
        by_return.setdefault(s["return_id"], []).append(s)

    # Only finished returns can lose a middle scan without looking "in progress"
    complete = [rid for rid, ss in by_return.items() if len(ss) == len(STEPS)]
    at_least_two = [rid for rid, ss in by_return.items() if len(ss) >= 2]

    picked = set()
    errors = []

    def pick(pool, n):
        chosen = rng.sample([rid for rid in pool if rid not in picked], n)
        picked.update(chosen)
        return chosen

    # 1. Missing scan: a middle step was never scanned, but later steps were
    for rid in pick(complete, 60):
        step = rng.choice(["received", "checked", "decided"])
        by_return[rid] = [s for s in by_return[rid] if s["step"] != step]
        errors.append({"return_id": rid, "error_type": "missing_scan", "step": step})

    # 2. Out of order: a step has a timestamp earlier than the step before it
    for rid in pick(at_least_two, 40):
        ss = by_return[rid]
        i = rng.randrange(1, len(ss))                # which step gets the wrong time
        ss[i]["scanned_at"] = ss[i - 1]["scanned_at"] - timedelta(hours=rng.uniform(1, 48))
        errors.append({"return_id": rid, "error_type": "out_of_order", "step": ss[i]["step"]})

    # 3. Duplicate scan: the same step was scanned twice at the same moment
    for rid in pick(list(by_return), 50):
        original = rng.choice(by_return[rid])
        by_return[rid].append(dict(original))
        errors.append({"return_id": rid, "error_type": "duplicate_scan", "step": original["step"]})

    new_scans = [s for rid in sorted(by_return) for s in by_return[rid]]
    errors.sort(key=lambda e: e["return_id"])
    return new_scans, errors


# ---------------------------------------------------------------- write to SQLite
def write_db(merchants, products, sales, returns, scans):
    if DB_PATH.exists():
        DB_PATH.unlink()
    con = sqlite3.connect(DB_PATH)
    con.executescript("""
        CREATE TABLE merchants (
            merchant_id    INTEGER PRIMARY KEY,
            merchant_name  TEXT NOT NULL,
            main_category  TEXT NOT NULL
        );
        CREATE TABLE products (
            product_id   INTEGER PRIMARY KEY,
            merchant_id  INTEGER NOT NULL REFERENCES merchants(merchant_id),
            category     TEXT NOT NULL,
            price        REAL NOT NULL
        );
        CREATE TABLE sales (
            product_id  INTEGER NOT NULL REFERENCES products(product_id),
            month       TEXT NOT NULL,            -- 'YYYY-MM'
            units_sold  INTEGER NOT NULL,
            PRIMARY KEY (product_id, month)
        );
        CREATE TABLE returns (
            return_id    INTEGER PRIMARY KEY,
            product_id   INTEGER NOT NULL REFERENCES products(product_id),
            merchant_id  INTEGER NOT NULL REFERENCES merchants(merchant_id),
            reason       TEXT NOT NULL,
            condition    TEXT NOT NULL,           -- new / opened / damaged
            outcome      TEXT                     -- restocked / written_off / NULL = still open
        );
        CREATE TABLE scans (
            scan_id     INTEGER PRIMARY KEY,
            return_id   INTEGER NOT NULL REFERENCES returns(return_id),
            step        TEXT NOT NULL,            -- received / checked / decided / restocked_or_written_off
            scanned_at  TEXT NOT NULL             -- 'YYYY-MM-DD HH:MM:SS'
        );
        CREATE INDEX idx_scans_return ON scans(return_id);
    """)
    con.executemany("INSERT INTO merchants VALUES (?, ?, ?)",
                    [(m["merchant_id"], m["merchant_name"], m["main_category"]) for m in merchants])
    con.executemany("INSERT INTO products VALUES (?, ?, ?, ?)",
                    [(p["product_id"], p["merchant_id"], p["category"], p["price"]) for p in products])
    con.executemany("INSERT INTO sales VALUES (?, ?, ?)",
                    [(s["product_id"], s["month"], s["units_sold"]) for s in sales])
    con.executemany("INSERT INTO returns VALUES (?, ?, ?, ?, ?, ?)",
                    [(r["return_id"], r["product_id"], r["merchant_id"], r["reason"], r["condition"], r["outcome"])
                     for r in sorted(returns, key=lambda r: r["return_id"])])
    con.executemany("INSERT INTO scans (return_id, step, scanned_at) VALUES (?, ?, ?)",
                    [(s["return_id"], s["step"], fmt(s["scanned_at"])) for s in scans])
    con.commit()
    con.close()


def write_errors(errors):
    ERRORS_PATH.parent.mkdir(exist_ok=True)
    with open(ERRORS_PATH, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["return_id", "error_type", "step"])
        writer.writeheader()
        writer.writerows(errors)


def main():
    rng = random.Random(SEED)
    merchants = make_merchants(rng)
    products = make_products(rng, merchants)
    sales = make_sales(rng, products)
    returns = make_returns(rng, products, sales, merchants)
    assign_check_times(rng, returns)
    scans = make_scans(rng, returns)
    scans, errors = plant_errors(rng, scans)
    write_db(merchants, products, sales, returns, scans)
    write_errors(errors)
    print(f"Wrote {DB_PATH.name}: {len(merchants)} merchants, {len(products)} products, "
          f"{len(returns)} returns, {len(scans)} scans")
    print(f"Wrote {ERRORS_PATH.relative_to(BASE_DIR)}: {len(errors)} planted errors")


if __name__ == "__main__":
    main()
