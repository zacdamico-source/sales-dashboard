"""Superstore Sales Dashboard - run with: streamlit run app/streamlit_app.py"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from sales import metrics as m  # noqa: E402
from sales.data import load_orders  # noqa: E402
from sales.geo import STATE_ABBREV  # noqa: E402

st.set_page_config(page_title="Superstore Sales Dashboard", page_icon="📊", layout="wide")

def money(v: float) -> str:
    return f"{'-' if v < 0 else ''}${abs(v):,.0f}"


def compact(v: float) -> str:
    sign = "-" if v < 0 else ""
    for size, suffix in ((1e6, "M"), (1e3, "K")):
        if abs(v) >= size:
            return f"{sign}${abs(v) / size:,.1f}{suffix}"
    return money(v)
COLORS = px.colors.qualitative.Safe


@st.cache_data
def get_data() -> pd.DataFrame:
    return load_orders()


df_all = get_data()

# ---------------------------------------------------------------- sidebar
st.sidebar.header("Filters")
min_d, max_d = df_all["order_date"].min().date(), df_all["order_date"].max().date()
default_start = pd.Timestamp(max_d.year, 1, 1).date()
date_range = st.sidebar.date_input(
    "Order date", value=(default_start, max_d), min_value=min_d, max_value=max_d
)
if not isinstance(date_range, tuple) or len(date_range) != 2:
    st.sidebar.info("Select an end date.")
    st.stop()
start, end = (pd.Timestamp(d) for d in date_range)


def multiselect(label: str, col: str) -> list[str]:
    opts = sorted(df_all[col].unique())
    return st.sidebar.multiselect(label, opts, default=opts)


regions = multiselect("Region", "region")
segments = multiselect("Segment", "segment")
categories = multiselect("Category", "category")

dim_mask = (
    df_all["region"].isin(regions)
    & df_all["segment"].isin(segments)
    & df_all["category"].isin(categories)
)
df_dims = df_all[dim_mask]  # dimension filters only, all dates (for YoY)
df = df_dims[df_dims["order_date"].between(start, end)]

st.sidebar.caption(
    "Data: Tableau *Sample Superstore* (US office-supply retailer, "
    f"{min_d:%b %Y} – {max_d:%b %Y})."
)

# ---------------------------------------------------------------- header + KPIs
st.title("📊 Superstore Sales Dashboard")
st.caption(
    f"{start:%b %d, %Y} – {end:%b %d, %Y} · {len(df):,} line items · "
    "changes compare to the same dates one year earlier"
)

if df.empty:
    st.warning("No orders match these filters.")
    st.stop()

pop = m.period_over_period(df_dims, start, end)


def delta(key: str, pts: bool = False) -> str | None:
    if pts:
        prev = pop[key]["previous"]
        return f"{(pop[key]['value'] - prev) * 100:+.1f} pts YoY" if prev else None
    c = pop[key]["change"]
    return None if c is None else f"{c:+.1%} YoY"


cols = st.columns(6)
cols[0].metric("Revenue", compact(pop["sales"]["value"]), delta("sales"))
cols[1].metric("Profit", compact(pop["profit"]["value"]), delta("profit"))
cols[2].metric("Profit margin", f"{pop['margin']['value']:.1%}", delta("margin", pts=True))
cols[3].metric("Orders", f"{pop['orders']['value']:,}", delta("orders"))
cols[4].metric("Avg order value", money(pop["avg_order_value"]["value"]), delta("avg_order_value"))
cols[5].metric(
    "Return rate", f"{pop['return_rate']['value']:.1%}", delta("return_rate", pts=True),
    delta_color="inverse",
)

tab_overview, tab_products, tab_regions, tab_data = st.tabs(
    ["Trends", "Products", "Regions", "Data"]
)

# ---------------------------------------------------------------- trends
with tab_overview:
    trend = m.monthly_trend(df)
    fig = px.bar(trend, x="month", y="sales", labels={"sales": "Revenue", "month": ""},
                 color_discrete_sequence=[COLORS[0]])
    fig.update_traces(name="Revenue", showlegend=True)
    fig.add_scatter(x=trend["month"], y=trend["sales_3mo_avg"], name="3-mo avg",
                    line=dict(color=COLORS[1], width=3))
    fig.add_scatter(x=trend["month"], y=trend["profit"], name="Profit",
                    line=dict(color=COLORS[2], dash="dot"))
    fig.update_layout(title="Monthly revenue & profit", hovermode="x unified",
                      yaxis_tickprefix="$", legend=dict(orientation="h", y=1.1))
    st.plotly_chart(fig, width="stretch")

    c1, c2 = st.columns(2)
    season = m.yearly_by_month(df_dims).reset_index().melt(id_vars="month", var_name="year", value_name="sales")
    season["year"] = season["year"].astype(str)
    fig = px.line(season, x="month", y="sales", color="year", markers=True,
                  title="Seasonality: revenue by month, each year (ignores date filter)",
                  labels={"sales": "Revenue", "month": "Month"}, color_discrete_sequence=COLORS)
    fig.update_xaxes(tickmode="array", tickvals=list(range(1, 13)),
                     ticktext=[pd.Timestamp(2000, i, 1).strftime("%b") for i in range(1, 13)])
    fig.update_layout(yaxis_tickprefix="$")
    c1.plotly_chart(fig, width="stretch")

    seg = m.breakdown(df, "segment")
    fig = px.pie(seg, names="segment", values="sales", hole=0.55, title="Revenue by customer segment",
                 color_discrete_sequence=COLORS)
    c2.plotly_chart(fig, width="stretch")

# ---------------------------------------------------------------- products
with tab_products:
    c1, c2 = st.columns(2)
    sub = m.breakdown(df, ["category", "sub_category"]).sort_values("sales")
    fig = px.bar(sub, x="sales", y="sub_category", color="category", orientation="h",
                 title="Revenue by sub-category", labels={"sales": "Revenue", "sub_category": ""},
                 color_discrete_sequence=COLORS, height=520)
    fig.update_layout(xaxis_tickprefix="$", yaxis_categoryorder="total ascending",
                      legend=dict(orientation="h", y=-0.15, title=None))
    c1.plotly_chart(fig, width="stretch")

    sub_p = sub.sort_values("profit")
    sub_p["result"] = sub_p["profit"].map(lambda p: "Loss" if p < 0 else "Profit")
    fig = px.bar(sub_p, x="profit", y="sub_category", orientation="h", color="result",
                 color_discrete_map={"Loss": "#d62728", "Profit": "#2ca02c"},
                 title="Profit by sub-category", labels={"profit": "Profit", "sub_category": ""},
                 hover_data={"margin": ":.1%"}, height=520)
    fig.update_layout(xaxis_tickprefix="$", showlegend=False)
    c2.plotly_chart(fig, width="stretch")

    c1 = st.container()
    metric = c1.radio("Rank products by", ["sales", "profit", "units"], horizontal=True,
                      format_func=str.title)
    worst = c1.toggle("Show bottom 10 instead")
    top = m.top_products(df, 10, metric, ascending=worst)
    c1.dataframe(
        top, hide_index=True, width="stretch",
        column_order=["product_name", "sub_category", "sales", "profit", "margin", "units"],
        column_config={
            "product_name": st.column_config.TextColumn("Product", width="large"),
            "sub_category": "Sub-category",
            "sales": st.column_config.NumberColumn("Revenue", format="dollar"),
            "profit": st.column_config.NumberColumn("Profit", format="dollar"),
            "margin": st.column_config.NumberColumn("Margin", format="percent"),
            "units": "Units",
        },
    )

    c1, c2 = st.columns(2)
    disc = m.discount_impact(df)
    fig = px.bar(disc, x="discount_band", y="margin", text_auto=".0%",
                 title="Discounts vs. profit margin", labels={"discount_band": "Discount", "margin": "Margin"},
                 color=disc["margin"] < 0, color_discrete_map={True: "#d62728", False: "#2ca02c"})
    fig.update_layout(yaxis_tickformat=".0%", showlegend=False)
    c1.plotly_chart(fig, width="stretch")
    worst_sub = m.breakdown(df, "sub_category").nsmallest(1, "profit").iloc[0]
    heavy = disc.iloc[2:]
    c2.markdown("#### What stands out")
    heavy_sales, heavy_profit = heavy["sales"].sum(), heavy["profit"].sum()
    outcome = f"but lost **{money(-heavy_profit)}**" if heavy_profit < 0 else f"and earned {money(heavy_profit)}"
    c2.markdown(
        "\n".join([
            f"- Orders discounted **over 20%** brought in {money(heavy_sales)} of revenue {outcome}.",
            f"- **{worst_sub['sub_category']}** is the weakest sub-category here "
            f"({money(worst_sub['profit'])} profit, {worst_sub['margin']:.1%} margin).",
            "- Use the filters to see whether this holds for a given region or segment.",
        ])
    )

# ---------------------------------------------------------------- regions
with tab_regions:
    states = m.breakdown(df, "state")
    states["code"] = states["state"].map(STATE_ABBREV)
    map_metric = st.radio("Map metric", ["sales", "profit", "margin"], horizontal=True,
                          format_func=lambda s: {"sales": "Revenue"}.get(s, s.title()))
    scale = "RdYlGn" if map_metric != "sales" else "Blues"
    fig = px.choropleth(states, locations="code", locationmode="USA-states", scope="usa",
                        color=map_metric, hover_name="state", color_continuous_scale=scale,
                        color_continuous_midpoint=0 if map_metric != "sales" else None,
                        hover_data={"code": False, "sales": ":$,.0f", "profit": ":$,.0f", "margin": ":.1%"},
                        title=f"{'Revenue' if map_metric == 'sales' else map_metric.title()} by state")
    fig.update_layout(height=520, margin=dict(l=0, r=0, t=50, b=0),
                      paper_bgcolor="rgba(0,0,0,0)", coloraxis_colorbar_title=None)
    fig.update_geos(bgcolor="rgba(0,0,0,0)", lakecolor="rgba(0,0,0,0)")
    st.plotly_chart(fig, width="stretch")

    c1, c2 = st.columns(2)
    reg = m.breakdown(df, ["region", "manager"])
    c1.dataframe(
        reg, hide_index=True, width="stretch",
        column_order=["region", "manager", "sales", "profit", "margin", "orders"],
        column_config={
            "region": "Region", "manager": "Regional manager",
            "sales": st.column_config.NumberColumn("Revenue", format="dollar"),
            "profit": st.column_config.NumberColumn("Profit", format="dollar"),
            "margin": st.column_config.NumberColumn("Margin", format="percent"),
            "orders": "Orders", "units": "Units",
        },
    )
    rc = m.breakdown(df, ["region", "category"])
    fig = px.bar(rc, x="region", y="sales", color="category", barmode="group",
                 title="Revenue by region & category", labels={"sales": "Revenue", "region": ""},
                 color_discrete_sequence=COLORS)
    fig.update_layout(yaxis_tickprefix="$")
    c2.plotly_chart(fig, width="stretch")

# ---------------------------------------------------------------- raw data
with tab_data:
    st.dataframe(df, hide_index=True, width="stretch")
    st.download_button("Download filtered data (CSV)", df.to_csv(index=False),
                       file_name="superstore_filtered.csv", mime="text/csv")
