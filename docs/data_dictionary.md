# Data dictionary

## `fact_monthly.csv`
| Column | Description |
|---|---|
| date | Month-end date |
| indicator_key | Indicator identifier (see `dim_indicator`) |
| value | Monthly value: average for exchange rates, month-end for interest rates, as published for monthly series |

## `fact_gdp_quarterly.csv`
| Column | Description |
|---|---|
| date / quarter_label | Quarter-end date and label, e.g. `2026 Q3` |
| sector | `Total GDP` or one of 10 production sectors |
| is_total | True for the total GDP row |
| real_gdp_rm | Real value added, constant 2022 prices, seasonally adjusted and annualised, R million |
| growth_yoy_pct | % change on the same quarter a year earlier |
| growth_qoq_saar_pct | % change on the previous quarter, annualised |
| share_of_gdp_pct | Sector's share of total real GDP |

## `latest_snapshot.csv`
| Column | Description |
|---|---|
| indicator_key, indicator, category, unit | Indicator details |
| latest_date, latest_value | Most recent month and value |
| is_month_to_date | True when the latest month isn't finished yet |
| previous_date, previous_value, change | Previous month and the change since then |
| year_ago_value, change_12m | Value 12 months earlier and the change since then |
| direction | Up / Down / Flat |
| assessment | Positive / Negative / Neutral for the economy (see methodology) |
| summary | Plain-English sentence describing the change |

## `dim_indicator.csv`
Indicator key, display name, category, unit, SARB series code, published frequency, how it's
turned into a monthly value, whether higher is better, and display order.

## `dim_date.csv`
Month-end date, year, quarter, month number and name, `YYYY-MM` and display labels.

## `run_metadata.json`
When the pipeline last ran, the date range covered, and the latest GDP quarter and growth rate.
