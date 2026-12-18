import pandas as pd
import pytest

from sales import metrics as m
from sales.data import RAW_PATH, load_orders, load_raw
from sales.geo import STATE_ABBREV


@pytest.fixture(scope="module")
def store():
    return load_raw(RAW_PATH)


@pytest.fixture(scope="module")
def orders():
    return load_orders()


def test_split_matches_known_superstore_shape(store):
    assert len(store.orders) == 9994
    assert store.orders["row_id"].is_unique
    assert store.orders[["order_date", "sales", "region"]].notna().all().all()
    assert len(store.managers) == 4
    assert set(store.managers["region"]) == {"West", "East", "Central", "South"}
    assert store.returns["order_id"].is_unique
    assert store.returns["order_id"].isin(store.orders["order_id"]).all()


def test_known_totals(orders):
    k = m.kpis(orders)
    assert k["sales"] == pytest.approx(2_297_200.86, abs=0.01)
    assert k["profit"] == pytest.approx(286_397.02, abs=0.01)
    assert k["orders"] == 5009
    assert k["customers"] == 793


def test_postal_codes_are_5_digit(orders):
    pc = orders["postal_code"].dropna()
    assert pc.str.fullmatch(r"\d{5}").all()


def test_every_state_maps_to_a_code(orders):
    assert set(orders["state"]) <= set(STATE_ABBREV)


def test_monthly_trend_sums_to_total(orders):
    t = m.monthly_trend(orders)
    assert t["sales"].sum() == pytest.approx(orders["sales"].sum())
    assert len(t) == 48


def test_period_over_period():
    df = pd.DataFrame({
        "order_date": pd.to_datetime(["2017-03-01", "2018-03-01"]),
        "sales": [100.0, 150.0], "profit": [10.0, 30.0], "order_id": ["a", "b"],
        "customer_id": ["x", "y"], "quantity": [1, 2], "returned": [False, True],
    })
    p = m.period_over_period(df, pd.Timestamp("2018-01-01"), pd.Timestamp("2018-12-31"))
    assert p["sales"]["change"] == pytest.approx(0.5)
    assert p["margin"]["value"] == pytest.approx(0.2)
    assert p["return_rate"]["value"] == 1.0


def test_discount_bands_tolerate_missing_band(orders):
    d = m.discount_impact(orders[orders["discount"] == 0])
    assert list(d["discount_band"]) == ["No discount", "1-20%", "21-40%", ">40%"]
    assert d["sales"].iloc[1:].sum() == 0


def test_discount_bands_cover_all_rows(orders):
    d = m.discount_impact(orders)
    assert d["sales"].sum() == pytest.approx(orders["sales"].sum())
