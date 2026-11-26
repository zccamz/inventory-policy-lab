"""Rebuild the daily sales extract from the UCI Online Retail workbook."""

import argparse
import csv
import gzip
import hashlib
import io
import os
import re
import shutil
import tempfile
import urllib.request
import zipfile
from collections import Counter
from datetime import date
from pathlib import Path

from openpyxl import load_workbook


ROOT = Path(__file__).resolve().parents[1]
SOURCE = "https://archive.ics.uci.edu/static/public/352/online+retail.zip"
WORKBOOK_SHA256 = "43465a06f2ccf7c8b5bd2892bc7defb52f97487934fe93b16ae4c3936424676d"
LAST_DATE = date(2011, 12, 8)
SKU = re.compile(r"[0-9]{5}[A-Za-z]?")
HEADERS = ("InvoiceNo", "StockCode", "Description", "Quantity", "InvoiceDate",
           "UnitPrice", "CustomerID", "Country")


def read_sales(archive):
    with zipfile.ZipFile(archive) as source:
        workbook_bytes = source.read("Online Retail.xlsx")
    if hashlib.sha256(workbook_bytes).hexdigest() != WORKBOOK_SHA256:
        raise ValueError("The source workbook differs from the documented UCI release.")

    workbook = load_workbook(io.BytesIO(workbook_bytes), read_only=True, data_only=True)
    totals = Counter()
    counts = Counter()
    latest_invoice = None
    try:
        rows = workbook.worksheets[0].values
        if tuple(next(rows)) != HEADERS:
            raise ValueError("Unexpected UCI workbook header.")
        for invoice, code, _, quantity, timestamp, price, _, country in rows:
            counts["source_rows"] += 1
            if latest_invoice is None or timestamp > latest_invoice:
                latest_invoice = timestamp
            if timestamp.date() > LAST_DATE:
                counts["excluded_final_day"] += 1
            elif country != "United Kingdom":
                counts["excluded_country"] += 1
            elif str(invoice).upper().startswith("C"):
                counts["excluded_cancellation"] += 1
            elif quantity <= 0 or price <= 0:
                counts["excluded_quantity_or_price"] += 1
            elif not SKU.fullmatch(str(code)):
                counts["excluded_stock_code"] += 1
            else:
                if int(quantity) != quantity:
                    raise ValueError(f"Non-integral quantity on invoice {invoice}")
                sku = str(code).upper()
                totals[timestamp.date(), sku] += int(quantity)
                counts["eligible_rows"] += 1
    finally:
        workbook.close()
    return totals, counts, latest_invoice


def write_sales(output, totals):
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=output.parent, delete=False) as staged:
        staged_path = Path(staged.name)
    try:
        with staged_path.open("wb") as raw:
            with gzip.GzipFile(filename="", fileobj=raw, mode="wb", mtime=0) as encoded:
                with io.TextIOWrapper(encoded, encoding="utf-8", newline="") as text:
                    writer = csv.writer(text, lineterminator="\n")
                    writer.writerow(("date", "sku", "units"))
                    for (day, sku), units in sorted(totals.items()):
                        writer.writerow((day.isoformat(), sku, units))
        os.replace(staged_path, output)
    finally:
        staged_path.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, help="Local UCI online+retail.zip. Downloads from UCI if omitted.")
    parser.add_argument("--output", type=Path, default=ROOT / "data/uk_daily_units.csv.gz")
    args = parser.parse_args()
    if args.archive:
        totals, counts, latest = read_sales(args.archive)
    else:
        with tempfile.TemporaryDirectory() as tmp:
            archive = Path(tmp) / "online-retail.zip"
            with urllib.request.urlopen(SOURCE, timeout=90) as response, archive.open("wb") as out:
                shutil.copyfileobj(response, out)
            totals, counts, latest = read_sales(archive)
    write_sales(args.output, totals)
    print(f"Latest source invoice: {latest}")
    for name, value in sorted(counts.items()):
        print(f"{name}: {value:,}")
    print(f"Daily SKU rows: {len(totals):,}; SKUs: {len({sku for _, sku in totals}):,}")
    print(f"Units: {sum(totals.values()):,}")


if __name__ == "__main__":
    main()
