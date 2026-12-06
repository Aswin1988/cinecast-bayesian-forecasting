"""Run the published-week geometric baseline with invented observations only."""

import csv
from pathlib import Path

import numpy as np

from cinecast.taiwan_baselines import Fit, Prefix, forecast

FIXTURE = Path(__file__).with_name("synthetic_admissions.csv")


def main():
    with FIXTURE.open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    if [r["selected_week"] for r in rows] != ["1", "2", "3"] or any(
        r["scenario"] != "synthetic_only" for r in rows
    ):
        raise ValueError("Expected the three-week synthetic example")
    prefix = Prefix(
        admissions=np.array([int(r["admissions"]) for r in rows]),
        sales=np.array([int(r["fictional_ticket_sales"]) for r in rows]),
        preceding_admissions=0,
    )
    # The example uses a fixed illustrative rate. It fits no model.
    admissions, sales = forecast(Fit("geometric", (0.35,)), prefix)
    print("SYNTHETIC DEMO (invented inputs, fictional currency units)")
    print("Selected week  Forecast admissions  Forecast ticket sales")
    for week, (count, value) in enumerate(zip(admissions, sales, strict=True), start=4):
        print(f"{week:>13}  {count:>19.2f}  {value:>21.2f}")
    print(
        f"Remaining total {admissions.sum():.2f} admissions, {sales.sum():.2f} fictional units"
    )


if __name__ == "__main__":
    main()
