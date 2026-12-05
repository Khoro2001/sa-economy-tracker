"""Run the pipeline: extract -> transform -> save tidy tables for the dashboards."""
from __future__ import annotations

import argparse
import json
import logging
from datetime import datetime, timezone

import pandas as pd

from . import config, extract, transform

log = logging.getLogger("pipeline")


def run(offline: bool = False) -> dict[str, pd.DataFrame]:
    if offline:
        raw = {n: pd.read_csv(config.RAW_DIR / f"{n}.csv", parse_dates=["date"]) for n in ("indicators", "gdp")}
    else:
        raw = extract.extract_all()
    monthly = transform.to_monthly(raw["indicators"])
    out = {
        "fact_monthly": monthly,
        "fact_gdp_quarterly": transform.gdp_quarterly(raw["gdp"]),
        "latest_snapshot": transform.latest_snapshot(monthly),
        "dim_indicator": transform.dim_indicator(),
        "dim_date": transform.dim_date(monthly),
    }
    config.PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    for name, df in out.items():
        df.to_csv(config.PROCESSED_DIR / f"{name}.csv", index=False, date_format="%Y-%m-%d")
    gdp = out["fact_gdp_quarterly"]
    total = gdp[gdp.is_total].dropna(subset=["growth_yoy_pct"])
    meta = {
        "refreshed_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "monthly_rows": len(monthly),
        "first_month": str(monthly["date"].min().date()),
        "latest_month": str(monthly["date"].max().date()),
        "latest_gdp_quarter": total["quarter_label"].iloc[-1] if len(total) else None,
        "latest_gdp_growth_yoy_pct": float(total["growth_yoy_pct"].iloc[-1]) if len(total) else None,
    }
    (config.PROCESSED_DIR / "run_metadata.json").write_text(json.dumps(meta, indent=2))
    log.info("Done: %s", meta)
    return out


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--offline", action="store_true", help="rebuild from data/raw instead of calling the API")
    run(p.parse_args().offline)


if __name__ == "__main__":
    main()
