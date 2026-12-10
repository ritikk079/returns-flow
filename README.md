# Returns Flow: how long until a returned parcel can be sold again?

**[Watch the launch video](https://ritikk079.github.io/assets/video/returns.mp4)**

**[Open the live dashboard](https://ritikk079.github.io/returns-flow/dashboard.html)** (runs in your browser, no download needed)

> **All data in this project is synthetic.** It was generated for this project by [`generate_data.py`](generate_data.py) and describes no real company.
> The idea comes from working in a fulfilment centre, where returned parcels wait in line before they can be sold again.

**Question:** A returned parcel arrives. How long until it can be sold again, where does it wait, and what does that waiting cost?

**Tools:** SQL (SQLite: CTEs, window functions, recursive CTE, percentiles), Python (data generation, tests), matplotlib, HTML/JavaScript dashboard.

![From return to sellable again](images/01_flow.png)

## Key findings (on the synthetic data)

**1. Backlog builds 1–3 weeks after each sales week.** The waiting pile reached **713 returns on 2 April**, after the March sales week, compared with about 100–170 in quiet weeks. Most of the backlog is returns that have not been checked yet.

![Backlog over time](images/02_backlog.png)

**2. Inspection is where the slow tail is.** A typical return is checked within **1.2 days**, but the slowest 10% wait **6+ days**. End to end, the median is **3.6 days** and the slowest 10% take **8.3+ days**. For those slowest returns, waiting for inspection takes a median of **6.4 days**, against under 1 day for the rest.

![Time per step](images/03_step_times.png)

**3. Slow returns come from peak weeks and four slow merchants.** Returns that arrived in the week of 30 March are **6.3×** more common among the slowest 10% than overall. Four merchants are **3–6×** over-represented, because they take days to decide what happens to a return. The reason or condition of the item matters much less (1.4× at most).

![Delay causes](images/06_delay_causes.png)

**4. Waiting stock peaks at €76k.** At the end of March, **€76k** of goods were waiting to be restocked or written off, against **€12k–25k** in quiet months. June ended with a smaller peak of **€49k**, after the 15 June sales week. Fashion and shoe merchants return **20–27%** of units sold, compared with **4–12%** for the others.

![Value waiting](images/04_waiting_value.png)

![Return rate by merchant](images/05_return_rate.png)

## Interactive dashboard

[`dashboard.html`](dashboard.html) is one self-contained page: download it and open it in any browser, with no server and no internet needed. You can filter it by merchant and by month, hover over the charts for exact numbers, and click a merchant in the table to filter by that merchant. It also works on a phone.

![Dashboard](images/00_dashboard.jpg)

## How it works

```
generate_data.py -> returns.db -> sql/*.sql -> results/*.csv -> images/*.png
                         |
                         +-> build_dashboard.py -> dashboard.html
tests.py: data checks find every planted error, and the dashboard equals the SQL
```

| Step | File | What it does |
|---|---|---|
| 1 | [`generate_data.py`](generate_data.py) | Builds 20 merchants, 400 products, 12,000 returns and ~47,000 scans (Jan–Jun 2026). Inspection can check 85 returns a day, first in first out, so backlog builds up on its own after busy weeks. It also plants 150 data errors on purpose and saves them to [`data/planted_errors.csv`](data/planted_errors.csv). |
| 2 | [`sql/setup_views.sql`](sql/setup_views.sql) | Turns one-row-per-scan into one-row-per-return with four timestamps, and flags returns with data problems. |
| 3 | [`sql/00_data_checks.sql`](sql/00_data_checks.sql) | Finds duplicate scans, missing scans and steps out of order. **Finds all 150 planted errors and nothing else.** |
| 4 | [`sql/01`](sql/01_return_rate_and_reasons.sql) – [`sql/04`](sql/04_waiting_stock_value.sql) | Return rate and reasons, time per step (median and P90), daily backlog (running total), value of waiting stock by age. |
| 5 | [`sql/05_delay_causes.sql`](sql/05_delay_causes.sql) | What makes a return slow: compares how common each merchant, reason, condition and arrival week is among the slowest 10% versus all returns. |
| 6 | [`run_sql.py`](run_sql.py) | Runs every query and saves the results to [`results/`](results). |
| 7 | [`make_charts.py`](make_charts.py) | Draws every chart from those results, so the charts always match the SQL. |
| 8 | [`build_dashboard.py`](build_dashboard.py) | Puts the clean data into [`dashboard_template.html`](dashboard_template.html) to make `dashboard.html`. |
| 9 | [`tests.py`](tests.py) | 10 tests: every planted error found, no false alarms, and the dashboard's numbers (step times, daily backlog, waiting value, return rates) equal the SQL results. |

### The data model

| Table | One row per | Key columns |
|---|---|---|
| `merchants` | merchant | merchant_id, main_category |
| `products` | product | product_id, merchant_id, category, price |
| `sales` | product and month | units_sold |
| `returns` | return | product_id, reason, condition, outcome |
| `scans` | scan | return_id, step, scanned_at |

Each return should be scanned once at every step: `received → checked → decided → restocked_or_written_off`.

## How to run

Needs Python 3.10+. The data has a fixed seed, so you get exactly the same numbers.

```bash
pip install -r requirements.txt
python generate_data.py     # creates returns.db and data/planted_errors.csv
python run_sql.py           # runs all queries, saves results/
python make_charts.py       # creates images/
python build_dashboard.py   # creates dashboard.html
python tests.py             # 10 tests, all should pass
```

You can also open `returns.db` in any SQLite tool (for example DB Browser for SQLite) and run the files in `sql/` yourself. Run `sql/setup_views.sql` first.

## Limits

- The data is made up. The patterns (peaks after sales, a capacity limit at inspection, slow merchants) were built into the generator, so the analysis shows that the queries **find** them. It does not prove they happen anywhere in real life.
- Value means the product's sale price. It ignores handling cost, the price falling while items wait, and storage space.
- Inspection capacity is the same every working day. Real sites add shifts when they get busy.
- Returns with data errors (150 of 12,000) are left out of the time and backlog analysis.
- "Slow" is defined as the slowest 10% end to end. A different cut-off would give different ratios, though the same causes stand out.
