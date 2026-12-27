"""Reproduce the five fictional ML Studio examples using only the standard library."""

import csv
import math
import random
from datetime import date, timedelta
from pathlib import Path

root = Path(__file__).resolve().parents[1] / "data/samples"
rng = random.Random(2404)


def write(name, header, rows):
    with (root / (name + ".csv")).open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)


houses = []
churn = []
segments = []
sensor = []
for i in range(300):
    area = rng.randint(580, 3200)
    age = rng.randint(1, 65)
    zone = rng.choice(["Central", "North", "West"])
    houses.append(
        [
            area,
            age,
            zone,
            round(
                45000
                + 168 * area
                - 900 * age
                + {"Central": 62000, "North": 21000, "West": 0}[zone]
                + rng.gauss(0, 19500)
            ),
        ]
    )
    months = rng.randint(1, 60)
    tickets = rng.randrange(7)
    fee = rng.randint(20, 100)
    plan = rng.choice(["Monthly", "Annual"])
    odds = (
        -1.3
        - 0.035 * months
        + 0.55 * tickets
        + 0.015 * (fee - 50)
        + (0.8 if plan == "Monthly" else -0.8)
    )
    churn.append(
        [
            months,
            tickets,
            fee,
            plan,
            "Left" if rng.random() < 1 / (1 + math.exp(-odds)) else "Stayed",
        ]
    )
    group = i % 3
    segments.append(
        [
            max(1, round(rng.gauss([4, 20, 45][group], 2))),
            round(max(2, rng.gauss([45, 135, 320][group], 18)), 2),
            max(1, round(rng.gauss([46, 20, 7][group], 4))),
        ]
    )
    abnormal = i % 29 == 0
    sensor.append(
        [
            (date(2025, 1, 1) + timedelta(days=i)).isoformat(),
            round(rng.gauss(72 + (18 if abnormal else 0), 2), 2),
            round(rng.gauss(2 + (3 if abnormal else 0), 0.3), 2),
            round(rng.gauss(32, 1), 2),
        ]
    )
write("ml_houses", ["area_sqft", "age_years", "district", "sale_price"], houses)
write(
    "ml_churn",
    ["tenure_months", "support_tickets", "monthly_fee", "contract", "outcome"],
    churn,
)
write("ml_segments", ["annual_orders", "average_basket", "days_since_order"], segments)
write("ml_sensors", ["reading_date", "temperature", "vibration", "pressure"], sensor)
write(
    "ml_sales",
    ["month", "sales"],
    [
        [
            f"{2017+i//12}-{1+i%12:02}-01",
            round(
                12000
                + 140 * i
                + 2200 * math.sin(2 * math.pi * i / 12)
                + rng.gauss(0, 310),
                2,
            ),
        ]
        for i in range(96)
    ],
)
