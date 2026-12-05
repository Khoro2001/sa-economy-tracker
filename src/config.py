"""Configuration: which South African Reserve Bank (SARB) series to track and how."""
from dataclasses import dataclass
from datetime import date
from pathlib import Path

API = "https://custom.resbank.co.za/SarbWebApi/WebIndicators/Shared/GetTimeseriesObservations"
ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"
PROCESSED_DIR = ROOT / "data" / "processed"
START_DATE = "2010-01-01"
END_DATE = date.today().isoformat()
REQUEST_TIMEOUT = 90


@dataclass(frozen=True)
class Indicator:
    code: str             # SARB time-series code
    key: str              # short name used in the data
    name: str             # display name
    category: str
    unit: str
    frequency: str        # D = daily, M = monthly (as published)
    monthly_agg: str      # how daily data becomes monthly: "mean" or "last"
    higher_is_better: bool | None  # used to colour changes; None = neutral
    decimals: int = 1


INDICATORS = [
    Indicator("CPI1000F", "cpi_inflation", "CPI inflation", "Inflation", "% y/y", "M", "last", False),
    Indicator("PPI1000F", "ppi_inflation", "PPI inflation", "Inflation", "% y/y", "M", "last", False),
    Indicator("MMRD002A", "policy_rate", "SARB policy (repo) rate", "Interest rates", "%", "D", "last", None, 2),
    Indicator("MMRD000A", "prime_rate", "Prime lending rate", "Interest rates", "%", "D", "last", None, 2),
    Indicator("EXCX135D", "usd_zar", "Rand per US dollar", "Exchange rates", "R", "D", "mean", False, 2),
    Indicator("EXCZ002D", "eur_zar", "Rand per euro", "Exchange rates", "R", "D", "mean", False, 2),
    Indicator("EXCZ001D", "gbp_zar", "Rand per British pound", "Exchange rates", "R", "D", "mean", False, 2),
    Indicator("DIFJ049B", "pmi", "Absa Purchasing Managers' Index", "Business cycle", "Index (50 = no change)", "M", "last", True),
    Indicator("MAN5008F", "retail_sales", "Real retail trade sales", "Business cycle", "Index 2019=100", "M", "last", True),
    Indicator("MPR0000B", "manufacturing", "Manufacturing production", "Business cycle", "Index 2015=100", "M", "last", True),
    Indicator("DIFN003A", "leading_indicator", "SARB composite leading indicator", "Business cycle", "Index 2019=100", "M", "last", True),
]

# Derived indicator, calculated in transform.py
REAL_POLICY_RATE = Indicator("DERIVED", "real_policy_rate", "Real policy rate (repo minus CPI)",
                             "Interest rates", "%", "M", "last", None, 2)

# Quarterly real GDP (constant 2022 prices, seasonally adjusted and annualised, R million)
GDP_TOTAL = ("NRI6006D", "Total GDP")
GDP_SECTORS = [
    ("NRI6631D", "Agriculture, forestry and fishing"),
    ("NRI6632D", "Mining and quarrying"),
    ("NRI6634D", "Manufacturing"),
    ("NRI6635D", "Electricity and water"),
    ("NRI6636D", "Construction"),
    ("NRI6638D", "Trade, catering and accommodation"),
    ("NRI6639D", "Transport, storage and communication"),
    ("NRI6640D", "Finance, real estate and business services"),
    ("NRI6643D", "General government services"),
    ("NRI6647D", "Personal services"),
]
