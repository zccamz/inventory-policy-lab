# How much inventory buys better service?

[中文版](README.md)

A buyer reviews 20 retail SKUs every Monday. With a seven-day supplier lead time, changing from a mean-demand target to a 90th-percentile target raised the **simulated unit fill rate from 71.68% to 88.22%**. It served **39,764 additional units** over 27 weeks and required **13,169 more units of inventory on hand on an average day**. The backtest replays UK sales from the UCI Online Retail dataset. [Data source, filters and license](data/DATA.md)

![Service versus stock for five policies at a seven-day lead time, and weekly fill rates for the mean and Q90 policies](results/inventory-service.png)

## A decision for the buyer

The answer depends on what one missed unit costs. Suppose one unit of unmet demand carries a penalty equal to **90 days of holding one unit**. At a seven-day lead time, the **90th-percentile target has the lowest simulated cost** among the five policies tested.

| Shortage penalty divided by daily unit holding cost | Lowest-cost target on this replay |
| --- | --- |
| Below 62.59 days | Mean demand |
| Between 62.59 and 119.91 days | 90th percentile |
| Above 119.91 days | 99th percentile |

The thresholds are rounded. Neighboring winners tie at the exact breakpoints. The calculation charges for each unit held at day-end and each demand unit missed, with common per-unit costs across SKUs. For example, moving from the 90th to the 95th percentile avoided 2,796 lost units at the cost of 371,223 extra inventory unit-days. At the 90-day penalty, those avoided losses are worth 251,640 inventory unit-days. [Scenario totals](results/summary.csv) · [Pairwise trade-offs](results/tradeoffs.csv)

## What the portfolio average hides

Weekly recorded sales for the cohort ranged from **4,433 to 15,543 units**, with a median of 8,283. Product 22084 sold 4,702 units during selection but only 162 in the 27-week evaluation. Both the mean and 90th-percentile policies filled all 162 units. The latter carried an extra **623 units on average** after the warm-up. For this SKU, a buyer would have reason to check whether the earlier volume still represented the product's sales prospects. [Selection cohort](results/cohort.csv) · [SKU results](results/sku_metrics.csv) · [Weekly results](results/weekly.csv)

## Backtest design

- **Freeze the assortment.** Rank SKUs by UK units invoiced from 3 January through 1 May 2011. Keep the top 20 among products with sales in at least 12 of those 17 weeks.
- **Build stock before scoring.** Start on 2 May with empty stock and an empty order pipeline. Carry four weeks of simulated orders and inventory into the evaluation from 30 May through 4 December. All five policies face the same 240,464 units of recorded sales.
- **Use only history available at each review.** Each Monday, target either mean demand or the 80th, 90th, 95th or 99th percentile of demand over the protection period. This period covers the supplier lead time plus seven days until the next review. Estimate targets using the previous 56 calendar days. The percentiles use complete, overlapping protection-period totals.
- **Replay the daily stock flow.** Receive due orders before review, subtract on-hand and outstanding inventory from the target when ordering, and fill demand from stock. Unmet units leave the system. Supplier lead times of 3, 7 and 14 days yield 15 scenarios.

The source records invoiced sales, and actual demand during retailer stockouts is unknown. Each simulated policy observes the full historical sales trace after each day, including units it could not fill in the simulation. The service and cost figures describe modeled outcomes on this sales history. A business case for deployment would also need supplier performance, stock availability, item-specific costs and capacity constraints.

## Reproduce the analysis

Run from the repository root with Python 3.10 or newer. The backtest and cost comparison use the standard library and the included compressed data.

```bash
python -m src.run_analysis
python -m unittest discover -s tests -v
python -m src.cost_frontier --lead-days 7 --penalty-days 90
```

To redraw the figure, install the optional dependencies with `python -m pip install -r requirements-optional.txt` and run `python -m src.plot_results`. The original workbook can also be used to rebuild the included extract. [Data preparation notes](data/DATA.md)
