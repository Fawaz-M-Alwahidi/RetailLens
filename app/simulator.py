"""Reproducible fictional retail ledger. No downloads or external records."""
from pathlib import Path

import numpy as np
import pandas as pd


def generate(rows=1_000_000, seed=42):
    if not 100 <= rows <= 1_000_000:
        raise ValueError("Choose 100 to 1,000,000 rows")
    rng = np.random.default_rng(seed)
    days = pd.date_range("2021-01-01", "2025-12-31")
    weights = np.linspace(1, 1.55, len(days)) * np.where(days.month >= 11, 1.65, 1)
    weights *= np.where(days.dayofweek >= 5, 1.15, 1)
    refunds = rows // 25
    n = rows - refunds
    day = rng.choice(len(days), n, p=weights / weights.sum())
    day[:2] = [0, len(days)-1]
    customers = rng.integers(1, 50001, n)
    markets = rng.choice(["United Kingdom", "Germany", "France", "Spain", "Canada", "Italy"],
                         50001, p=[.4, .18, .15, .12, .09, .06])
    products = 3000
    sku = rng.integers(products, size=n)
    popular = rng.random(n) < .35
    sku[popular] %= 100
    types = np.array(["Desk lamp", "Travel mug", "Yoga mat", "Backpack", "Headphones", "Planter"])
    catalog = np.arange(products)
    names = np.array([f"{types[i % 6]} {i+1:04d}" for i in catalog])
    categories = np.array(["Lighting", "Kitchen", "Fitness", "Travel", "Audio", "Garden"])
    prices = rng.integers(500, 20000, products)
    costs = np.rint(prices * rng.uniform(.35, .75, products)).astype(int)
    discount = rng.choice([0, 10, 20, 30], n, p=[.65, .2, .1, .05])
    qty = rng.choice([1, 2, 3, 5], n, p=[.6, .25, .1, .05])
    paid = np.rint(prices[sku] * (100-discount) / 100).astype(int)
    df = pd.DataFrame({
        "Invoice": np.arange(1, n+1), "InvoiceDate": days[day], "Customer ID": customers,
        "Country": pd.Categorical(markets[customers]), "Product ID": sku+1,
        "Description": pd.Categorical.from_codes(sku, names),
        "Category": pd.Categorical(categories[sku % 6]),
        "Supplier": pd.Categorical.from_codes(sku % 60, [f"Vendor {i+1:02d}" for i in range(60)]),
        "Stock": rng.integers(0, 65, products)[sku],
        "Quantity": qty, "List Price": prices[sku]/100, "Discount": discount/100,
        "Price": paid/100, "Unit Cost": costs[sku]/100,
        "Revenue": qty*paid/100, "Profit": qty*(paid-costs[sku])/100,
    })
    # Reverse distinct purchases after delivery, within the observation window.
    idx = rng.choice(np.flatnonzero(day < len(days)-30), refunds, replace=False)
    returns = df.iloc[idx].copy()
    returns["InvoiceDate"] += pd.to_timedelta(rng.integers(1, 31, refunds), unit="D")
    for key in ["Quantity", "Revenue", "Profit"]:
        returns[key] *= -1
    return pd.concat([df, returns], ignore_index=True).sort_values("InvoiceDate", ignore_index=True)


if __name__ == "__main__":
    path = Path(__file__).resolve().parents[1] / "data/synthetic.csv"
    path.parent.mkdir(exist_ok=True)
    generate().to_csv(path, index=False)
    print(path)
