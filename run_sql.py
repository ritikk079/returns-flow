"""
Run the SQL files against returns.db and save each result as CSV in results/.

Run all:      python run_sql.py
Run one:      python run_sql.py sql/02_step_times.sql
"""

import csv
import sqlite3
import sys
from pathlib import Path

BASE_DIR = Path(__file__).parent
DB_PATH = BASE_DIR / "returns.db"
SQL_DIR = BASE_DIR / "sql"
RESULTS_DIR = BASE_DIR / "results"


def connect():
    if not DB_PATH.exists():
        sys.exit("returns.db not found. Run: python generate_data.py")
    con = sqlite3.connect(DB_PATH)
    con.executescript((SQL_DIR / "setup_views.sql").read_text(encoding="utf-8"))
    return con


def split_statements(sql_text):
    """A file can hold more than one query, separated by ';'. Comments are kept with their query."""
    statements, current = [], []
    for line in sql_text.splitlines():
        current.append(line)
        if line.strip().endswith(";") and not line.strip().startswith("--"):
            statement = "\n".join(current).strip()
            if any(l.strip() and not l.strip().startswith("--") for l in current):
                statements.append(statement)
            current = []
    return statements


def run_file(con, path):
    """Return a list of (column names, rows), one per query in the file."""
    results = []
    for statement in split_statements(path.read_text(encoding="utf-8")):
        cursor = con.execute(statement)
        columns = [c[0] for c in cursor.description]
        results.append((columns, cursor.fetchall()))
    return results


def save(path, results):
    RESULTS_DIR.mkdir(exist_ok=True)
    for i, (columns, rows) in enumerate(results):
        suffix = "" if len(results) == 1 else f"_{chr(ord('a') + i)}"
        out = RESULTS_DIR / f"{path.stem}{suffix}.csv"
        with open(out, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(columns)
            writer.writerows(rows)


def print_table(columns, rows, limit=12):
    widths = [max(len(str(c)), *(len(str(r[i])) for r in rows[:limit])) if rows else len(str(c))
              for i, c in enumerate(columns)]
    print("  ".join(str(c).ljust(w) for c, w in zip(columns, widths)))
    for row in rows[:limit]:
        print("  ".join(str(v).ljust(w) for v, w in zip(row, widths)))
    if len(rows) > limit:
        print(f"... {len(rows) - limit} more rows")


def main():
    con = connect()
    files = [Path(a) for a in sys.argv[1:]] or sorted(SQL_DIR.glob("[0-9][0-9]_*.sql"))
    for path in files:
        print(f"\n=== {path.name} ===")
        try:
            results = run_file(con, path)
        except sqlite3.Error as e:
            print(f"Not run: {e}")
            continue
        for columns, rows in results:
            print_table(columns, rows)
            print()
        save(path, results)
    con.close()


if __name__ == "__main__":
    main()
