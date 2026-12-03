# Returns Flow

How long a returned parcel takes to become sellable again. All data is synthetic; keep that stated clearly in anything user-facing.

## Run

Python 3.10+. Run in this order:

```
pip install -r requirements.txt
python generate_data.py     # returns.db, data/planted_errors.csv
python run_sql.py           # results/
python make_charts.py       # images/
python build_dashboard.py   # dashboard.html
python tests.py             # 10 tests, all should pass
```

## Rules

- `dashboard.html`, `results/` and the chart PNGs in `images/` are generated. Change the source (`dashboard_template.html`, `sql/`, `make_charts.py`) and rebuild.
- The dashboard's JavaScript, the SQL and `tests.py` compute the same numbers. Change them together.
- The seed in `generate_data.py` is fixed. Changing the generator changes the numbers quoted in `README.md`.
- `sql/setup_views.sql` must run before the other queries (`run_sql.connect()` does this).
- The dashboard is published with GitHub Pages: https://ritikk079.github.io/returns-flow/dashboard.html
