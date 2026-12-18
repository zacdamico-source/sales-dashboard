"""Pure aggregation functions behind the dashboard (no Streamlit imports)."""
from __future__ import annotations

import pandas as pd


def kpis(df: pd.DataFrame) -> dict[str, float]:
    sales = df["sales"].sum()
    profit = df["profit"].sum()
    orders = df["order_id"].nunique()
    returned = df.loc[df["returned"], "order_id"].nunique() if "returned" in df else 0
    return {
        "sales": sales,
        "profit": profit,
        "margin": profit / sales if sales else 0.0,
        "orders": orders,
        "customers": df["customer_id"].nunique(),
        "avg_order_value": sales / orders if orders else 0.0,
        "units": int(df["quantity"].sum()),
        "return_rate": returned / orders if orders else 0.0,
    }


def pct_change(current: float, previous: float) -> float | None:
    if not previous:
        return None
    return (current - previous) / abs(previous)


def period_over_period(df: pd.DataFrame, start: pd.Timestamp, end: pd.Timestamp) -> dict:
    """KPIs for [start, end] vs. the same window one year earlier."""
    cur = df[df["order_date"].between(start, end)]
    prev = df[df["order_date"].between(start - pd.DateOffset(years=1), end - pd.DateOffset(years=1))]
    cur_k, prev_k = kpis(cur), kpis(prev)
    return {
        k: {"value": v, "previous": prev_k[k], "change": pct_change(v, prev_k[k]) if len(prev) else None}
        for k, v in cur_k.items()
    }


def monthly_trend(df: pd.DataFrame) -> pd.DataFrame:
    out = (
        df.set_index("order_date")
        .resample("MS")[["sales", "profit"]]
        .sum()
        .reset_index()
        .rename(columns={"order_date": "month"})
    )
    out["sales_3mo_avg"] = out["sales"].rolling(3, min_periods=1).mean()
    return out


def yearly_by_month(df: pd.DataFrame) -> pd.DataFrame:
    """Sales by calendar month with one column per year, for seasonality."""
    t = df.assign(year=df["order_date"].dt.year, month=df["order_date"].dt.month)
    return t.pivot_table(index="month", columns="year", values="sales", aggfunc="sum").fillna(0)


def breakdown(df: pd.DataFrame, by: str | list[str]) -> pd.DataFrame:
    g = df.groupby(by, observed=True).agg(
        sales=("sales", "sum"),
        profit=("profit", "sum"),
        orders=("order_id", "nunique"),
        units=("quantity", "sum"),
    )
    g["margin"] = g["profit"] / g["sales"]
    return g.sort_values("sales", ascending=False).reset_index()


def top_products(df: pd.DataFrame, n: int = 10, metric: str = "sales", ascending: bool = False) -> pd.DataFrame:
    g = breakdown(df, ["product_name", "category", "sub_category"])
    return g.sort_values(metric, ascending=ascending).head(n).reset_index(drop=True)


def discount_impact(df: pd.DataFrame) -> pd.DataFrame:
    bins = [-0.001, 0, 0.2, 0.4, 1.0]
    labels = ["No discount", "1-20%", "21-40%", ">40%"]
    t = df.assign(discount_band=pd.cut(df["discount"], bins=bins, labels=labels))
    out = breakdown(t, "discount_band").set_index("discount_band")
    out = out.reindex(labels).fillna({"sales": 0, "profit": 0, "orders": 0, "units": 0})
    return out.rename_axis("discount_band").reset_index()
