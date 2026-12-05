import numpy as np
import pandas as pd
import pytest

from src import transform


def _daily(code, start, values):
    dates = pd.date_range(start, periods=len(values), freq="D")
    return pd.DataFrame({"code": code, "date": dates, "value": values})


def test_daily_exchange_rate_is_month_average():
    raw = _daily("EXCX135D", "2026-01-01", [10.0] * 31 + [20.0] * 28)
    m = transform.to_monthly(raw).set_index("date")["value"]
    assert m[pd.Timestamp("2026-01-31")] == 10.0
    assert m[pd.Timestamp("2026-02-28")] == 20.0


def test_daily_interest_rate_is_month_end_value():
    raw = _daily("MMRD002A", "2026-01-01", [7.5] * 20 + [7.25] * 11)
    m = transform.to_monthly(raw).set_index("date")["value"]
    assert m[pd.Timestamp("2026-01-31")] == 7.25


def test_real_policy_rate_is_repo_minus_cpi():
    raw = pd.concat([
        pd.DataFrame({"code": "MMRD002A", "date": pd.to_datetime(["2026-10-31"]), "value": [7.25]}),
        pd.DataFrame({"code": "CPI1000F", "date": pd.to_datetime(["2026-10-31"]), "value": [5.2]}),
    ])
    m = transform.to_monthly(raw)
    real = m[m.indicator_key == "real_policy_rate"]["value"].iloc[0]
    assert real == pytest.approx(2.05)


def test_gdp_growth_rates():
    dates = pd.date_range("2024-03-31", periods=6, freq="QE")
    values = [100, 101, 102, 103, 104, 105]
    raw = pd.DataFrame({"code": "NRI6006D", "date": dates, "value": values})
    g = transform.gdp_quarterly(raw).set_index("quarter_label")
    assert g.loc["2025 Q1", "growth_yoy_pct"] == pytest.approx(4.0)
    assert g.loc["2025 Q1", "growth_qoq_saar_pct"] == pytest.approx(((104 / 103) ** 4 - 1) * 100, abs=0.01)
    assert g.loc["2025 Q1", "share_of_gdp_pct"] == 100.0


def test_snapshot_summary_and_assessment():
    monthly = pd.DataFrame({
        "date": pd.to_datetime(["2026-09-30", "2026-10-31", "2026-09-30", "2026-10-31"]),
        "indicator_key": ["cpi_inflation", "cpi_inflation", "pmi", "pmi"],
        "value": [4.5, 5.2, 48.0, 50.5],
    })
    snap = transform.latest_snapshot(monthly, as_of="2026-12-05").set_index("indicator_key")
    assert snap.loc["cpi_inflation", "summary"] == "CPI inflation rose to 5.2% in October 2026, from 4.5% in September 2026."
    assert snap.loc["cpi_inflation", "assessment"] == "Negative"   # higher inflation is bad
    assert snap.loc["pmi", "assessment"] == "Positive"            # higher PMI is good
    assert pd.isna(snap.loc["pmi", "change_12m"])  # no data a year earlier


def test_rand_wording_and_month_to_date():
    monthly = pd.DataFrame({
        "date": pd.to_datetime(["2026-11-30", "2026-12-31"]),
        "indicator_key": ["usd_zar", "usd_zar"], "value": [16.98, 17.41],
    })
    row = transform.latest_snapshot(monthly, as_of="2026-12-05").iloc[0]
    assert row["summary"] == ("The rand weakened against the US dollar, averaging R17.41 so far in December 2026 "
                              "compared with R16.98 in November 2026.")
    assert row["is_month_to_date"]
