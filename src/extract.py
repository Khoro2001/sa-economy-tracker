"""Extract: download time series from the South African Reserve Bank's public web API."""
from __future__ import annotations

import logging
import time

import pandas as pd
import requests

from . import config

log = logging.getLogger(__name__)
SESSION = requests.Session()
SESSION.headers["User-Agent"] = "sa-economy-tracker (portfolio project)"


def fetch_series(code: str, start: str = config.START_DATE, end: str = config.END_DATE, retries: int = 4) -> pd.DataFrame:
    url = f"{config.API}/{code}/{start}/{end}"
    for attempt in range(1, retries + 1):
        try:
            resp = SESSION.get(url, timeout=config.REQUEST_TIMEOUT)
            resp.raise_for_status()
            rows = resp.json() or []
            df = pd.DataFrame(rows)
            if df.empty:
                log.warning("%s returned no data", code)
                return pd.DataFrame(columns=["code", "date", "value"])
            df = df.rename(columns={"Period": "date", "Value": "value"})[["date", "value"]]
            df["date"] = pd.to_datetime(df["date"]).dt.normalize()
            df["code"] = code
            return df[["code", "date", "value"]].sort_values("date")
        except (requests.RequestException, ValueError) as exc:
            if attempt == retries:
                raise
            wait = 3 * attempt
            log.warning("%s failed (%s); retry %s in %ss", code, exc, attempt, wait)
            time.sleep(wait)
    raise RuntimeError("unreachable")


def extract_all() -> dict[str, pd.DataFrame]:
    config.RAW_DIR.mkdir(parents=True, exist_ok=True)
    indicators = pd.concat([fetch_series(i.code) for i in config.INDICATORS], ignore_index=True)
    gdp_codes = [config.GDP_TOTAL] + config.GDP_SECTORS
    gdp = pd.concat([fetch_series(code) for code, _ in gdp_codes], ignore_index=True)
    indicators.to_csv(config.RAW_DIR / "indicators.csv", index=False)
    gdp.to_csv(config.RAW_DIR / "gdp.csv", index=False)
    log.info("Downloaded %s indicator rows and %s GDP rows", len(indicators), len(gdp))
    return {"indicators": indicators, "gdp": gdp}
