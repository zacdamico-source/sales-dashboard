# Superstore Sales Dashboard

**Live app:** https://sales-dashboard-kluwrlsw3xess8sbefxdjj.streamlit.app/

An interactive Streamlit dashboard for the Tableau **Sample Superstore** dataset:
9,994 order lines from a US office-supply retailer, Jan 2015 – Dec 2018, about $2.3M in revenue.

## What it shows

| Tab | Contents |
|---|---|
| **KPI header** | Revenue, profit, margin, orders, average order value, return rate, each compared with the same dates one year earlier |
| **Trends** | Monthly revenue and profit with a 3-month average, seasonality by year, revenue split by customer segment |
| **Products** | Revenue and profit by sub-category (loss-makers in red), top or bottom 10 products, how discounts affect margin, plus auto-generated takeaways |
| **Regions** | State map (revenue, profit or margin), regional manager scorecard, region × category |
| **Data** | The filtered rows, with a CSV download |

Sidebar filters: date range, region, segment, category.

**Headline finding:** orders with no discount earn about a 30% margin. Orders discounted by more than 20% lose money, and above 40% the margin is −77%. Tables, Bookcases and Supplies lose money across the full period.

## Data

`data/raw/superstore.csv` comes from
[leonism/sample-superstore](https://github.com/leonism/sample-superstore). That file is the three
sheets of the original Excel workbook stacked into one CSV (Orders → People → Returns), so
`src/sales/data.py` splits it on the embedded header rows. It then:

- parses dates and restores the leading zero on New England ZIP codes
- adds `days_to_ship`, the regional `manager` and a `returned` flag (296 orders were returned)
- writes `data/processed/{orders,managers,returns}.csv`, which the app reads

The cleaned totals match the well-known reference figures: $2,297,200.86 revenue, $286,397.02 profit, 5,009 orders and 793 customers. The tests check these numbers.

## Run locally

```bash
uv venv .venv --python 3.12
uv pip install --python .venv/bin/python -r app/requirements.txt pytest
PYTHONPATH=src .venv/bin/python -m sales.data   # rebuild data/processed (optional)
.venv/bin/streamlit run app/streamlit_app.py
.venv/bin/python -m pytest -q
```


## Layout

```
app/streamlit_app.py   dashboard UI (Streamlit + Plotly)
app/requirements.txt   hosted dependency set
src/sales/data.py      raw → clean pipeline
src/sales/metrics.py   pure aggregation functions (KPIs, trends, breakdowns)
src/sales/geo.py       state name → USPS code for the map
tests/                 data-integrity, metric and Streamlit AppTest UI tests
```

## Deploy

Streamlit Community Cloud: repo `zacdamico-source/sales-dashboard`, branch `main`,
main file `app/streamlit_app.py`. No secrets are needed.
