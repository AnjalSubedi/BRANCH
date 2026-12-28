"""Shared tools. All money is integer cents. Each row represents one order."""
import csv
import random
import sqlite3
from collections import defaultdict
from contextlib import closing
from pathlib import Path

DATA = Path(__file__).parent / "data" / "sales.csv"
FIELDS = "order_id product category revenue cost quantity order_date region customer_id".split()


def generate(path=DATA, seed=42):
    rng = random.Random(seed)
    regions = ["North", "South", "East", "West"]
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(FIELDS)
        for order in range(1, 1001):
            item = rng.randint(1, 20)
            qty = rng.randint(1, 5)
            revenue = (500 + item * 125) * qty
            cost = revenue * (40 + (item * 17) % 54) // 100
            writer.writerow([order, f"P{item:02}", f"C{item % 4}", revenue, cost, qty,
                             f"2025-{rng.randint(1,12):02}-{rng.randint(1,28):02}",
                             rng.choice(regions), rng.randint(1, 350)])


def load(path):
    with path.open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    if not rows or set(rows[0]) != set(FIELDS):
        raise ValueError("Expected a nonempty sales CSV with the documented columns")
    for row in rows:
        for field in ("revenue", "cost", "quantity"):
            row[field] = int(row[field])
    return rows


def totals(rows, by, metric):
    sums = defaultdict(int)
    for row in rows:
        value = row["revenue"]
        if metric == "profit":
            value -= row["cost"]
        sums[row[by]] += value
    return dict(sums)


def rank(sums, k):
    return sorted(sums.items(), key=lambda pair: (-pair[1], pair[0]))[:k]


def execute(task, inputs, path):
    op = task["op"]
    if op == "load":
        return load(path)
    if op in ("totals", "top_groups"):
        result = totals(inputs[0], task["by"], task["metric"])
        return result if op == "totals" else rank(result, task["k"])
    if op == "rank":
        return rank(inputs[0], task["k"])
    if op == "report":
        return {"products": inputs[0], "region": inputs[1][0]}
    raise ValueError("Unknown tool")


def reference(path, metric):
    """Independent SQL calculation. Never supplied to the planner or workers."""
    with closing(sqlite3.connect(":memory:")) as db:
        db.execute("CREATE TABLE sales(product TEXT, region TEXT, revenue INTEGER, cost INTEGER)")
        with path.open(encoding="utf-8", newline="") as f:
            db.executemany("INSERT INTO sales VALUES (:product,:region,:revenue,:cost)",
                           csv.DictReader(f))
        expr = {"profit": "revenue-cost", "revenue": "revenue"}[metric]
        products = db.execute(f"""SELECT product, SUM({expr}) AS total FROM sales
                                  GROUP BY product ORDER BY total DESC, product LIMIT 5""").fetchall()
        region = db.execute("""SELECT region, SUM(revenue) AS total FROM sales
                               GROUP BY region ORDER BY total DESC, region LIMIT 1""").fetchone()
    return {"products": products, "region": region}
