"""Reproduce the original fictional retail ledger."""
import csv
import random
from datetime import date, timedelta
from pathlib import Path

rng = random.Random(83)
rows = []
for i in range(824):
    value = max(8, round(rng.gauss(148, 52), 2))
    rows.append([f"ORD-{10001+i}", (date(2025, 1, 1) + timedelta(days=i % 365)).isoformat(),
                 rng.choice(["West", "North", "East", "South"]), rng.choice(["Home", "Outdoor", "Apparel", "Tech"]),
                 rng.choice(["Online", "Retail", "Partner"]), value if i % 47 else "",
                 rng.randint(1, 8), rng.choice(["Standard", "Express"]) if i % 31 else ""])
with (Path(__file__).resolve().parents[1] / "data/samples/retail_orders.csv").open("w", newline="", encoding="utf-8") as file:
    writer = csv.writer(file)
    writer.writerow(["order_id", "order_date", "region", "category", "channel", "order_value", "quantity", "shipping"])
    writer.writerows(rows + rows[13:21])
