"""Render the README figure from the committed backtest tables."""

import csv
from datetime import date
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
from matplotlib.ticker import MaxNLocator, PercentFormatter


RESULTS = Path(__file__).resolve().parents[1] / "results"
INK = "#162F37"
MUTED = "#536974"
TEAL = "#087E7F"
RUST = "#A74928"
PAPER = "#FCFBF7"


def read_csv(name):
    with (RESULTS / name).open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def main():
    summary = [r for r in read_csv("summary.csv") if int(r["lead_days"]) == 7]
    weekly = read_csv("weekly.csv")
    plt.rcParams.update({
        "font.size": 10, "text.color": INK, "axes.labelcolor": MUTED,
        "xtick.color": MUTED, "ytick.color": MUTED, "axes.edgecolor": "#A1B2B3",
        "font.family": "DejaVu Sans",
    })
    fig, (left, right) = plt.subplots(1, 2, figsize=(12, 5.7), facecolor=PAPER)
    fig.subplots_adjust(left=.072, right=.973, top=.73, bottom=.21, wspace=.28)
    fig.text(.072, .91, "Weekly replenishment under a 7-day lead time",
             fontsize=22, fontweight="bold")
    fig.text(.072, .843, "20 UK retail SKUs   /   27 scored weeks   /   simulated unit fill rate",
             fontsize=10.5, color=MUTED)
    for axis in (left, right):
        axis.set_facecolor(PAPER)
        axis.spines[["top", "right", "left"]].set_visible(False)
        axis.tick_params(axis="both", length=0, pad=6, labelsize=9)
        axis.set_axisbelow(True)
        axis.grid(True, axis="y", color="#DDE4E2", linewidth=.8)
        axis.yaxis.set_major_formatter(PercentFormatter(xmax=1, decimals=0))

    left.set_title("Service gained and stock carried", loc="left", fontsize=13, pad=14,
                   fontweight="bold")
    stocks = [float(r["mean_end_inventory_units"]) / 1000 for r in summary]
    rates = [float(r["fill_rate"]) for r in summary]
    left.plot(stocks, rates, color="#9AB8B5", lw=1.4, zorder=1)
    offsets = {"mean": (6, 4), "q80": (-1, -17), "q90": (-13, 9),
               "q95": (2, -15), "q99": (4, 5)}
    for row, stock, rate in zip(summary, stocks, rates):
        name = row["policy"]
        color = TEAL if name == "q90" else RUST if name == "mean" else MUTED
        left.scatter(stock, rate, s=65 if name in {"mean", "q90"} else 34,
                     color=color, edgecolor=PAPER, linewidth=1, zorder=2)
        left.annotate(name.capitalize() if name == "mean" else name.upper(), (stock, rate),
                      xytext=offsets[name], textcoords="offset points", color=color,
                      fontsize=9, fontweight="bold")
    left.set_xlim(min(stocks)-1.7, max(stocks)+2.7)
    left.set_ylim(min(rates)-.035, max(rates)+.036)
    left.xaxis.set_major_locator(MaxNLocator(5, integer=True))
    left.set_xlabel("Mean end-of-day stock (thousand units)", labelpad=13)
    left.set_ylabel("Unit fill rate", labelpad=4)

    right.set_title("Week-to-week service", loc="left", fontsize=13, pad=14, fontweight="bold")
    for name, color, style in (("mean", RUST, "--"), ("q90", TEAL, "-")):
        rows = [r for r in weekly if r["policy"] == name]
        x = [date.fromisoformat(r["week_start"]) for r in rows]
        y = [float(r["fill_rate"]) for r in rows]
        right.plot(x, y, ls=style, color=color, lw=1.9, label=name.capitalize() if name=="mean" else name.upper())
        if name == "q90":
            worst = min(range(len(y)), key=y.__getitem__)
            right.scatter(x[worst], y[worst], s=35, color=TEAL, zorder=3)
            right.annotate(f"{y[worst]:.1%}", (x[worst], y[worst]), xytext=(-7, -12),
                           textcoords="offset points", ha="right", fontsize=9, color=TEAL,
                           bbox={"facecolor": PAPER, "edgecolor": "none", "pad": 1})
    right.xaxis.set_major_locator(mdates.MonthLocator())
    right.xaxis.set_major_formatter(mdates.DateFormatter("%b"))
    right.set_ylim(.38, 1.035)
    right.set_yticks([.4, .6, .8, 1])
    right.set_xlabel("Week starting in 2011", labelpad=13)
    right.legend(loc="lower left", frameon=False, ncol=2, fontsize=9)
    fig.text(.072, .055, "Source: UCI Online Retail. Historical invoiced sales act as the demand trace. "
             "Inventory and unfilled units are simulated.", color=MUTED, fontsize=8.5)
    fig.savefig(RESULTS / "inventory-service.png", dpi=155, facecolor=PAPER)
    plt.close(fig)


if __name__ == "__main__":
    main()
