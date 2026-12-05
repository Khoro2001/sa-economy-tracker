"""Transform: turn raw SARB series into a tidy monthly fact table, quarterly GDP growth,
and a 'what changed this month' snapshot."""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import config

BY_CODE = {i.code: i for i in config.INDICATORS}
BY_KEY = {i.key: i for i in config.INDICATORS + [config.REAL_POLICY_RATE]}


def to_monthly(raw: pd.DataFrame) -> pd.DataFrame:
    """One value per indicator per month-end. Daily series are averaged (exchange rates)
    or take the month-end value (interest rates), as set in config."""
    frames = []
    for code, grp in raw.groupby("code"):
        ind = BY_CODE.get(code)
        if ind is None:
            continue
        s = grp.set_index(pd.to_datetime(grp["date"]))["value"].astype(float).sort_index()
        monthly = s.resample("ME").mean() if ind.monthly_agg == "mean" else s.resample("ME").last()
        frames.append(pd.DataFrame({"date": monthly.index, "indicator_key": ind.key, "value": monthly.values}))
    out = pd.concat(frames, ignore_index=True).dropna(subset=["value"])
    return add_real_policy_rate(out)


def add_real_policy_rate(monthly: pd.DataFrame) -> pd.DataFrame:
    wide = monthly.pivot_table(index="date", columns="indicator_key", values="value")
    if {"policy_rate", "cpi_inflation"} <= set(wide.columns):
        real = (wide["policy_rate"] - wide["cpi_inflation"]).dropna()
        extra = pd.DataFrame({"date": real.index, "indicator_key": "real_policy_rate", "value": real.values})
        monthly = pd.concat([monthly, extra], ignore_index=True)
    return monthly.sort_values(["indicator_key", "date"]).reset_index(drop=True)


def gdp_quarterly(raw: pd.DataFrame) -> pd.DataFrame:
    names = dict([config.GDP_TOTAL] + config.GDP_SECTORS)
    df = raw.copy()
    df["date"] = pd.to_datetime(df["date"]) + pd.offsets.QuarterEnd(0)
    df["sector"] = df["code"].map(names)
    df = df.dropna(subset=["sector"]).sort_values(["sector", "date"])
    df = df.rename(columns={"value": "real_gdp_rm"})
    g = df.groupby("sector")["real_gdp_rm"]
    df["growth_yoy_pct"] = (g.pct_change(4, fill_method=None) * 100).round(2)
    # Quarter-on-quarter, seasonally adjusted and annualised: the headline Stats SA style number
    df["growth_qoq_saar_pct"] = (((1 + g.pct_change(1, fill_method=None)) ** 4 - 1) * 100).round(2)
    df["is_total"] = df["sector"] == config.GDP_TOTAL[1]
    total = df[df.is_total].set_index("date")["real_gdp_rm"]
    df["share_of_gdp_pct"] = (df["real_gdp_rm"] / df["date"].map(total) * 100).round(2)
    df.loc[df.is_total, "share_of_gdp_pct"] = 100.0
    df["quarter_label"] = df["date"].dt.year.astype(str) + " Q" + df["date"].dt.quarter.astype(str)
    return df[["date", "quarter_label", "sector", "is_total", "real_gdp_rm", "growth_yoy_pct",
               "growth_qoq_saar_pct", "share_of_gdp_pct"]].reset_index(drop=True)


def _fmt(value: float, ind: config.Indicator) -> str:
    if ind.unit.startswith("%"):
        return f"{value:.{ind.decimals}f}%"
    if ind.unit == "R":
        return f"R{value:.2f}"
    return f"{value:.{ind.decimals}f}"


def _assessment(change: float, ind: config.Indicator) -> str:
    if pd.isna(change) or abs(change) < 1e-9:
        return "Neutral"
    if ind.higher_is_better is None:
        return "Neutral"
    good = change > 0 if ind.higher_is_better else change < 0
    return "Positive" if good else "Negative"


def _summary(ind: config.Indicator, latest, prev, latest_date, prev_date, as_of: pd.Timestamp) -> str:
    month = latest_date.strftime("%B %Y")
    when = f"so far in {month}" if latest_date > as_of else f"in {month}"
    prev_when = prev_date.strftime("%B %Y")
    change = latest - prev
    if ind.unit == "R":  # Rand per foreign currency: a higher number means a weaker rand
        currency = ind.name.replace("Rand per ", "the ")
        if abs(change) < 1e-9:
            return f"The rand was unchanged against {currency} at {_fmt(latest, ind)} {when}."
        move = "weakened" if change > 0 else "strengthened"
        return (f"The rand {move} against {currency}, averaging {_fmt(latest, ind)} {when} "
                f"compared with {_fmt(prev, ind)} in {prev_when}.")
    if abs(change) < 1e-9:
        return f"{ind.name} was unchanged at {_fmt(latest, ind)} {when}."
    verb = "rose" if change > 0 else "fell"
    return f"{ind.name} {verb} to {_fmt(latest, ind)} {when}, from {_fmt(prev, ind)} in {prev_when}."


def latest_snapshot(monthly: pd.DataFrame, as_of: str | None = None) -> pd.DataFrame:
    as_of_ts = pd.Timestamp(as_of or config.END_DATE)
    rows = []
    for key, grp in monthly.groupby("indicator_key"):
        ind = BY_KEY[key]
        s = grp.set_index("date")["value"].sort_index()
        if len(s) < 2:
            continue
        latest_date, latest = s.index[-1], s.iloc[-1]
        prev_date, prev = s.index[-2], s.iloc[-2]
        year_ago = s.get(latest_date - pd.offsets.MonthEnd(12), np.nan)
        change = latest - prev
        change_12m = latest - year_ago if pd.notna(year_ago) else np.nan
        summary = _summary(ind, latest, prev, latest_date, prev_date, as_of_ts)
        rows.append({
            "indicator_key": key, "indicator": ind.name, "category": ind.category, "unit": ind.unit,
            "latest_date": latest_date.date(), "is_month_to_date": bool(latest_date > as_of_ts), "latest_value": round(latest, 4),
            "previous_date": prev_date.date(), "previous_value": round(prev, 4),
            "change": round(change, 4), "year_ago_value": round(year_ago, 4) if pd.notna(year_ago) else None,
            "change_12m": round(change_12m, 4) if pd.notna(change_12m) else None,
            "direction": "Up" if change > 0 else "Down" if change < 0 else "Flat",
            "assessment": _assessment(change, ind), "summary": summary,
        })
    order = {i.key: n for n, i in enumerate(config.INDICATORS + [config.REAL_POLICY_RATE])}
    out = pd.DataFrame(rows)
    return out.sort_values("indicator_key", key=lambda s: s.map(order)).reset_index(drop=True)


def dim_indicator() -> pd.DataFrame:
    return pd.DataFrame([{
        "indicator_key": i.key, "indicator": i.name, "category": i.category, "unit": i.unit,
        "sarb_code": i.code, "published_frequency": {"D": "Daily", "M": "Monthly"}[i.frequency],
        "monthly_aggregation": "Month average" if i.monthly_agg == "mean" else "Month-end value",
        "higher_is_better": i.higher_is_better, "sort_order": n,
    } for n, i in enumerate(config.INDICATORS + [config.REAL_POLICY_RATE])])


def dim_date(monthly: pd.DataFrame) -> pd.DataFrame:
    dates = pd.date_range(monthly["date"].min(), monthly["date"].max(), freq="ME")
    return pd.DataFrame({
        "date": dates, "year": dates.year, "quarter": "Q" + dates.quarter.astype(str),
        "month_number": dates.month, "month_name": dates.strftime("%b"),
        "year_month": dates.strftime("%Y-%m"), "month_label": dates.strftime("%b %Y"),
    })
