"""
Make the charts in images/ from the SQL results in results/.

Every number in a chart comes from a SQL result file, so the charts
always match the queries.

Run:  python run_sql.py      (creates results/)
      python make_charts.py  (creates images/)
"""

import csv
from datetime import date
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

BASE_DIR = Path(__file__).parent
RESULTS = BASE_DIR / "results"
IMAGES = BASE_DIR / "images"

# Colours (one palette for every chart)
SURFACE = "#fcfcfb"
INK = "#0b0b0b"
INK_2 = "#52514e"
MUTED = "#898781"
GRID = "#e1e0d9"
AXIS = "#c3c2b7"
BLUE = "#2a78d6"
ORANGE = "#eb6834"
BLUE_RAMP = ["#86b6ef", "#3987e5", "#1c5cab", "#0d366b"]   # light -> dark = young -> old

SALE_WEEKS = [date(2026, 3, 9), date(2026, 5, 25)]

plt.rcParams.update({
    "font.family": ["Segoe UI", "DejaVu Sans"],
    "font.size": 11,
    "figure.facecolor": SURFACE,
    "axes.facecolor": SURFACE,
    "axes.edgecolor": AXIS,
    "axes.labelcolor": INK_2,
    "axes.titlecolor": INK,
    "xtick.color": MUTED,
    "ytick.color": MUTED,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.grid": True,
    "axes.axisbelow": True,
    "grid.color": GRID,
    "grid.linewidth": 0.8,
    "savefig.dpi": 160,
    "savefig.bbox": "tight",
    "savefig.facecolor": SURFACE,
})


def read(name):
    with open(RESULTS / name, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def title(ax, main, sub):
    ax.set_title(main, loc="left", fontsize=15, fontweight="bold", pad=28)
    ax.text(0, 1.02, sub, transform=ax.transAxes, fontsize=10.5, color=INK_2, va="bottom")


def footnote(fig):
    fig.text(0.01, -0.02, "Synthetic data generated for this project. Not real company data.",
             fontsize=8.5, color=MUTED)


# ---------------------------------------------------------------- 1. flow overview
def chart_flow():
    rows = read("02_step_times.csv")
    stages = {r["stage"]: r for r in rows}
    boxes = ["Received", "Checked", "Decided", "Restocked /\nwritten off"]
    gaps = ["received -> checked", "checked -> decided", "decided -> restocked / written off"]
    total = stages["total: received -> done"]

    fig, ax = plt.subplots(figsize=(11, 2.9))
    ax.set_xlim(0.1, 10.9)
    ax.set_ylim(0.4, 3.4)
    ax.axis("off")

    xs = [0.2, 3.0, 5.8, 8.6]
    for x, label in zip(xs, boxes):
        ax.add_patch(FancyBboxPatch((x, 1.5), 2.2, 1.0, boxstyle="round,pad=0,rounding_size=0.18",
                                    fc=BLUE, ec="none"))
        ax.text(x + 1.1, 2.0, label, ha="center", va="center", color="white",
                fontsize=12.5, fontweight="bold")
    for i, gap in enumerate(gaps):
        x0, x1 = xs[i] + 2.25, xs[i + 1] - 0.05
        ax.annotate("", xy=(x1, 2.0), xytext=(x0, 2.0),
                    arrowprops=dict(arrowstyle="-|>", color=AXIS, lw=2))
        s = stages[gap]
        ax.text((x0 + x1) / 2, 1.15, f"{s['median_days']} d", ha="center", fontsize=14,
                fontweight="bold", color=INK)
        ax.text((x0 + x1) / 2, 0.8, f"slowest 10%: {s['p90_days']}+ d", ha="center",
                fontsize=9.5, color=INK_2)

    ax.text(0.2, 3.15, "From return to sellable again", fontsize=15, fontweight="bold", color=INK)
    ax.text(0.2, 2.8, f"Median {total['median_days']} days end to end; the slowest 10% take "
                      f"{total['p90_days']}+ days. Numbers under arrows are median days per step.",
            fontsize=10.5, color=INK_2)
    ax.text(0.2, 0.45, "Synthetic data generated for this project. Not real company data.",
            fontsize=8.5, color=MUTED)
    fig.savefig(IMAGES / "01_flow.png")
    plt.close(fig)


# ---------------------------------------------------------------- 2. backlog over time
def chart_backlog():
    rows = read("03_backlog_per_day.csv")
    days = [date.fromisoformat(r["day"]) for r in rows]
    backlog = [int(r["backlog"]) for r in rows]
    unchecked = [int(r["not_yet_checked"]) for r in rows]

    fig, ax = plt.subplots(figsize=(11, 4.6))
    for sale in SALE_WEEKS:
        ax.axvspan(sale, date.fromordinal(sale.toordinal() + 7), color=GRID, alpha=0.7, lw=0)
        ax.text(date.fromordinal(sale.toordinal() + 3), 330, "sales week", fontsize=9, color=INK_2,
                rotation=90, ha="center", va="center")

    ax.plot(days, backlog, color=BLUE, lw=2, label="All returns waiting")
    ax.plot(days, unchecked, color=ORANGE, lw=2, label="Not yet checked")

    peak = max(range(len(backlog)), key=backlog.__getitem__)
    ax.plot(days[peak], backlog[peak], "o", ms=8, color=BLUE, mec=SURFACE, mew=2)
    ax.annotate(f"Peak: {backlog[peak]} returns waiting\n({days[peak]:%d %b})",
                xy=(days[peak], backlog[peak]), xytext=(18, -6), textcoords="offset points",
                fontsize=10, color=INK, va="top")

    ax.text(days[-1], backlog[-1], "  all waiting", color=INK_2, fontsize=9.5, va="center")
    ax.text(days[-1], unchecked[-1], "  not yet checked", color=INK_2, fontsize=9.5, va="center")

    ax.set_ylim(0, max(backlog) * 1.12)
    ax.xaxis.set_major_locator(mdates.MonthLocator())
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%b"))
    ax.grid(axis="x", visible=False)
    ax.set_ylabel("Returns")
    ax.legend(loc="upper left", frameon=False, ncol=2, bbox_to_anchor=(0, 1.0))
    title(ax, "Backlog builds 1-3 weeks after each sales week",
          "Returns received but not yet restocked or written off, end of each day")
    footnote(fig)
    fig.savefig(IMAGES / "02_backlog.png")
    plt.close(fig)


# ---------------------------------------------------------------- 3. step times
def chart_step_times():
    rows = [r for r in read("02_step_times.csv") if not r["stage"].startswith("total")]
    labels = ["Received → checked", "Checked → decided", "Decided → done"]
    median = [float(r["median_days"]) for r in rows]
    p90 = [float(r["p90_days"]) for r in rows]

    fig, ax = plt.subplots(figsize=(11, 3.8))
    y = range(len(rows))
    h = 0.34
    ax.barh([i - h / 2 - 0.02 for i in y], median, height=h, color=BLUE, label="Median")
    ax.barh([i + h / 2 + 0.02 for i in y], p90, height=h, color=ORANGE, label="Slowest 10% (P90)")
    for i in y:
        ax.text(median[i] + 0.08, i - h / 2 - 0.02, f"{median[i]} d", va="center", fontsize=10, color=INK)
        ax.text(p90[i] + 0.08, i + h / 2 + 0.02, f"{p90[i]} d", va="center", fontsize=10, color=INK)

    ax.set_yticks(list(y), labels)
    ax.tick_params(axis="y", colors=INK, length=0, labelsize=11)
    ax.invert_yaxis()
    ax.grid(axis="y", visible=False)
    ax.set_xlabel("Days")
    ax.set_xlim(0, max(p90) * 1.15)
    ax.legend(loc="lower right", frameon=False)
    title(ax, "Inspection is where the slow tail lives",
          "Typical return vs the slowest 10%, days per step")
    footnote(fig)
    fig.savefig(IMAGES / "03_step_times.png")
    plt.close(fig)


# ---------------------------------------------------------------- 4. waiting value
def chart_waiting_value():
    rows = read("04_waiting_stock_value.csv")
    months = sorted({r["snapshot_date"] for r in rows})
    groups = ["1: 0-2 days", "2: 3-7 days", "3: 8-14 days", "4: 15+ days"]
    value = {(r["snapshot_date"], r["age_group"]): float(r["value_eur"]) for r in rows}

    fig, ax = plt.subplots(figsize=(11, 4.4))
    x = range(len(months))
    bottom = [0.0] * len(months)
    for g, colour in zip(groups, BLUE_RAMP):
        vals = [value.get((m, g), 0) / 1000 for m in months]
        if not any(vals):
            continue                        # e.g. nothing waited 15+ days: leave it out of the legend
        ax.bar(x, vals, bottom=bottom, color=colour, width=0.6, label=g.split(": ")[1],
               edgecolor=SURFACE, linewidth=2)
        bottom = [b + v for b, v in zip(bottom, vals)]
    for i, total in enumerate(bottom):
        ax.text(i, total + 1.2, f"€{total:.0f}k", ha="center", fontsize=10.5, color=INK, fontweight="bold")

    ax.set_xticks(list(x), [date.fromisoformat(m).strftime("%b") for m in months])
    ax.tick_params(axis="x", colors=INK, length=0)
    ax.grid(axis="x", visible=False)
    ax.set_ylabel("Value waiting (€ thousand)")
    ax.set_ylim(0, max(bottom) * 1.15)
    ax.legend(title="Age since received", loc="upper left", bbox_to_anchor=(0.56, 1.0),
              frameon=False, alignment="left")
    title(ax, "Stock tied up in returns, at month end",
          "Sale value of returns received but not yet restocked or written off")
    footnote(fig)
    fig.savefig(IMAGES / "04_waiting_value.png")
    plt.close(fig)


# ---------------------------------------------------------------- 5. return rate
def chart_return_rate():
    rows = read("01_return_rate_and_reasons_a.csv")
    rows.sort(key=lambda r: float(r["return_rate_pct"]))
    labels = [f"{r['merchant_name']}  ·  {r['main_category']}" for r in rows]
    rates = [float(r["return_rate_pct"]) for r in rows]

    fig, ax = plt.subplots(figsize=(11, 6.6))
    ax.barh(labels, rates, color=BLUE, height=0.65)
    for i, r in enumerate(rows):
        ax.text(rates[i] + 0.3, i, f"{rates[i]}%  ·  top reason: {r['top_reason'].replace('_', ' ')}",
                va="center", fontsize=9, color=INK_2)
    ax.tick_params(axis="y", colors=INK, length=0, labelsize=9.5)
    ax.grid(axis="y", visible=False)
    ax.set_xlim(0, max(rates) * 1.55)
    ax.set_xlabel("Return rate (% of units sold)")
    title(ax, "Fashion and shoe merchants get the most returns",
          "Returns ÷ units sold, January–June, by merchant and main category")
    footnote(fig)
    fig.savefig(IMAGES / "05_return_rate.png")
    plt.close(fig)


# ---------------------------------------------------------------- 6. delay causes
def chart_delay_causes():
    rows = read("05_delay_causes_a.csv")[:8]
    rows.reverse()                                   # biggest at the top
    kind = {"merchant": "Merchant", "arrival_week": "Arrived week of", "reason": "Reason",
            "condition": "Condition"}

    def label(r):
        v = r["cause_value"]
        if r["cause_type"] == "arrival_week":
            v = date.fromisoformat(v).strftime("%d %b")
        elif r["cause_type"] == "merchant":
            v = v.replace("Merchant ", "")
        return f"{kind[r['cause_type']]} {v.replace('_', ' ')}"

    ratios = [float(r["ratio"]) for r in rows]
    fig, ax = plt.subplots(figsize=(11, 4.6))
    ax.barh([label(r) for r in rows], ratios, color=BLUE, height=0.62)
    ax.axvline(1, color=INK_2, lw=1, ls=(0, (3, 3)))
    ax.text(1.05, len(rows) - 0.45, "1× = no effect", fontsize=9, color=INK_2)
    for i, r in enumerate(rows):
        ax.text(ratios[i] + 0.08, i, f"{ratios[i]:.1f}×   ({r['share_of_slow_pct']}% of slow vs "
                                     f"{r['share_of_all_pct']}% of all)", va="center", fontsize=9.5, color=INK_2)
    ax.tick_params(axis="y", colors=INK, length=0, labelsize=10.5)
    ax.grid(axis="y", visible=False)
    ax.set_xlim(0, max(ratios) * 1.6)
    ax.set_xlabel("How much more common among the slowest 10% than among all returns")
    title(ax, "Slow returns come from peak weeks and four slow merchants",
          "Causes over-represented among returns in the slowest 10% (received → done)")
    footnote(fig)
    fig.savefig(IMAGES / "06_delay_causes.png")
    plt.close(fig)


def main():
    if not RESULTS.exists():
        raise SystemExit("results/ not found. Run: python run_sql.py")
    IMAGES.mkdir(exist_ok=True)
    chart_flow()
    chart_backlog()
    chart_step_times()
    chart_waiting_value()
    chart_return_rate()
    chart_delay_causes()
    print(f"Wrote 6 charts to {IMAGES.name}/")


if __name__ == "__main__":
    main()
