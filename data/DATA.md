# UK daily invoiced units

`uk_daily_units.csv.gz` aggregates positive merchandise invoice lines for customers resident in the United Kingdom. It covers 1 December 2010 through 8 December 2011 inclusive. The source is a UK online gift retailer whose customers include wholesalers. Chen, D. (2015), *Online Retail*, UCI Machine Learning Repository. [Dataset and citation](https://doi.org/10.24432/C5BW33)

The original data and this filtered, aggregated extract are distributed under Creative Commons Attribution 4.0 International. Preserve the attribution to Daqing Chen and identify the transformation when sharing the extract. [Source dataset and licensing](https://archive.ics.uci.edu/dataset/352/online+retail) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)

## Fields and coverage

| Column | Meaning |
| --- | --- |
| `date` | Invoice calendar date, using the clock recorded in the source workbook |
| `sku` | Merchandise stock code as uppercase text |
| `units` | Sum of positive eligible invoice quantities for this date and SKU |

The file has 258,787 unique date–SKU rows for 3,783 SKUs and 4,561,279 units. It is sparse. Of the 373 calendar days, 304 have positive eligible lines for at least one product. A missing date–SKU combination contributes zero **recorded** sales on a daily calendar. The data contain no measures of shelf availability, lost demand, inventory, supplier deliveries or business opening hours. A series of zeroes can therefore also reflect closures, discontinued products or stockouts.

## Transformation audit

The counts apply in the order shown. Each excluded line appears in exactly one row of the audit.

| Step | Lines |
| --- | ---: |
| All invoice lines in the workbook | 541,909 |
| Exclude 9 December 2011, whose final recorded invoice is at 12:50 | 1,632 |
| Exclude customer countries other than `United Kingdom` | 46,251 |
| Exclude invoice numbers beginning with C, case-insensitively | 7,849 |
| Exclude remaining rows with quantity ≤ 0 or unit price ≤ 0 | 2,499 |
| Exclude stock codes outside five ASCII digits plus an optional letter | 1,469 |
| Eligible lines entering aggregation | 482,209 |

The stock-code rule drops many administrative entries such as postage and fees. Letter suffixes are uppercased before grouping. All eligible source rows count, including repeated-looking rows, since the workbook lacks a unique invoice-line identifier. The extract contains no customer IDs, invoice numbers or individual order details.

These are gross positive invoiced units. The filter excludes returns and cancellation lines and does not link reversals to earlier positive lines. For example, SKU 23166 has a 74,215-unit invoice at 10:01 on 18 January 2011, followed by an equal cancellation at 10:17. The gross series retains that spike. The source also lacks unfilled customer requests. An inventory replay using these series measures performance against a sales proxy.

## Regenerate

The compressed CSV is ready for offline use. Recreating it from the original XLSX additionally requires openpyxl. From the repository root, run:

```bash
python -m pip install openpyxl==3.1.5
python src/prepare_data.py
```

To reuse a downloaded copy of the official ZIP, run `python src/prepare_data.py --archive path/to/online-retail.zip`. The script verifies the workbook checksum and atomically replaces the aggregate after a successful parse. [Official download](https://archive.ics.uci.edu/static/public/352/online+retail.zip)

| Checked content | SHA-256 |
| --- | --- |
| Source `Online Retail.xlsx` | `43465a06f2ccf7c8b5bd2892bc7defb52f97487934fe93b16ae4c3936424676d` |
| Uncompressed UTF-8 CSV, LF line endings | `9922cc4aeb02f497bfd90161d5742a90c5d0ffad204c5008a781d188f0a131cc` |
