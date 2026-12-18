"""Load and clean the Sample Superstore dataset.

The raw CSV (data/raw/superstore.csv) is the three sheets of the original
Superstore Excel workbook stacked into one file:

1. Orders  - 9,994 line items with the full 21-column header.
2. People  - a "Person,Region" header row followed by regional managers.
3. Returns - a "Returned,Order ID" header row followed by returned order IDs.

Only the Orders block has values beyond the first two columns, so the blocks
are split on the embedded header rows.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
RAW_PATH = ROOT / "data" / "raw" / "superstore.csv"
PROCESSED_DIR = ROOT / "data" / "processed"

ORDER_COLUMNS = {
    "Row ID": "row_id",
    "Order ID": "order_id",
    "Order Date": "order_date",
    "Ship Date": "ship_date",
    "Ship Mode": "ship_mode",
    "Customer ID": "customer_id",
    "Customer Name": "customer_name",
    "Segment": "segment",
    "Country": "country",
    "City": "city",
    "State": "state",
    "Postal Code": "postal_code",
    "Region": "region",
    "Product ID": "product_id",
    "Category": "category",
    "Sub-Category": "sub_category",
    "Product Name": "product_name",
    "Sales": "sales",
    "Quantity": "quantity",
    "Discount": "discount",
    "Profit": "profit",
}


@dataclass
class Superstore:
    orders: pd.DataFrame
    managers: pd.DataFrame
    returns: pd.DataFrame


def split_raw(raw: pd.DataFrame) -> Superstore:
    """Split the stacked raw frame into orders, managers and returns."""
    first, second = raw.columns[0], raw.columns[1]
    is_header = raw[first].isin(["Person", "Returned"])
    header_idx = list(raw.index[is_header])
    if len(header_idx) != 2:
        raise ValueError(f"Expected 2 embedded header rows, found {len(header_idx)}")
    people_start, returns_start = header_idx

    orders = raw.loc[: people_start - 1]
    people = raw.loc[people_start + 1 : returns_start - 1, [first, second]]
    returns = raw.loc[returns_start + 1 :, [first, second]]

    managers = people.set_axis(["manager", "region"], axis=1).reset_index(drop=True)
    returns = (
        returns.set_axis(["returned", "order_id"], axis=1)
        .query("returned == 'Yes'")[["order_id"]]
        .drop_duplicates()  # the sheet lists an order once per returned line
        .reset_index(drop=True)
    )
    return Superstore(orders=clean_orders(orders), managers=managers, returns=returns)


def clean_orders(orders: pd.DataFrame) -> pd.DataFrame:
    df = orders.rename(columns=ORDER_COLUMNS)[list(ORDER_COLUMNS.values())].copy()
    df["row_id"] = df["row_id"].astype(int)
    for col in ("order_date", "ship_date"):
        df[col] = pd.to_datetime(df[col], format="%m/%d/%Y")
    df["quantity"] = df["quantity"].astype(int)
    # Some New England ZIP codes lose their leading zero in the CSV, and one
    # city (Burlington, VT) has no code at all.
    df["postal_code"] = (
        df["postal_code"].astype("Int64").astype("string").str.zfill(5)
    )
    df["days_to_ship"] = (df["ship_date"] - df["order_date"]).dt.days
    return df.sort_values("row_id").reset_index(drop=True)


def load_raw(path: Path = RAW_PATH) -> Superstore:
    raw = pd.read_csv(path, encoding="latin-1", dtype={"Row ID": str})
    return split_raw(raw)


def build_processed(out_dir: Path = PROCESSED_DIR) -> Superstore:
    """Write cleaned orders (with returned flag + manager) and lookup tables."""
    store = load_raw()
    orders = store.orders.merge(store.managers, on="region", how="left")
    orders["returned"] = orders["order_id"].isin(store.returns["order_id"])
    out_dir.mkdir(parents=True, exist_ok=True)
    orders.to_csv(out_dir / "orders.csv", index=False)
    store.managers.to_csv(out_dir / "managers.csv", index=False)
    store.returns.to_csv(out_dir / "returns.csv", index=False)
    return Superstore(orders=orders, managers=store.managers, returns=store.returns)


def load_orders(path: Path = PROCESSED_DIR / "orders.csv") -> pd.DataFrame:
    """Load the cleaned orders file used by the dashboard."""
    return pd.read_csv(
        path,
        parse_dates=["order_date", "ship_date"],
        dtype={"postal_code": "string"},
    )


if __name__ == "__main__":
    s = build_processed()
    print(
        f"orders={len(s.orders):,} managers={len(s.managers)} "
        f"returned_orders={len(s.returns):,} -> {PROCESSED_DIR}"
    )
