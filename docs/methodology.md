# Methodology

## Goal
Track South Africa's economy in one place, using the most authoritative public source, the
South African Reserve Bank (SARB). The report answers four questions:

1. **Is inflation under control, and how is the Reserve Bank responding?** CPI and PPI inflation, the repo rate, the real repo rate
2. **What is the rand doing?** Rand per US dollar, euro and pound
3. **Is the economy growing, and which sectors are driving it?** Real GDP growth, overall and by sector
4. **Where is the business cycle heading?** Absa PMI, retail sales, manufacturing production, the SARB leading indicator

## Data source
All series come from the SARB's public web API (`custom.resbank.co.za/SarbWebApi`), endpoint
`WebIndicators/Shared/GetTimeseriesObservations/{code}/{start}/{end}`, from January 2010 onwards.

| Indicator | SARB code | Published | Original compiler |
|---|---|---|---|
| CPI inflation (% y/y) | CPI1000F | Monthly | Stats SA |
| PPI inflation (% y/y) | PPI1000F | Monthly | Stats SA |
| Repo (policy) rate | MMRD002A | Daily | SARB |
| Prime lending rate | MMRD000A | Daily | SARB |
| Rand per US dollar / euro / pound | EXCX135D / EXCZ002D / EXCZ001D | Daily | SARB |
| Absa Purchasing Managers' Index | DIFJ049B | Monthly | Absa / BER |
| Real retail trade sales | MAN5008F | Monthly | Stats SA |
| Manufacturing production | MPR0000B | Monthly | Stats SA |
| Composite leading indicator | DIFN003A | Monthly | SARB |
| Real GDP, total and 10 sectors (constant 2022 prices, seasonally adjusted, annualised) | NRI6006D and NRI66xxD | Quarterly | Stats SA |

## Transformations
- **Daily to monthly.** Exchange rates are averaged over the month, the standard way to report
  currency trends. Interest rates take the **month-end** value, which reflects the rate in force
  after any Monetary Policy Committee decision.
- **Current month.** Values for the current month are month-to-date and are labelled as such.
- **Real repo rate** = repo rate − CPI inflation for the same month. A positive real rate means
  monetary policy is restrictive.
- **GDP growth**
  - Year-on-year: real GDP compared with the same quarter a year earlier.
  - Quarter-on-quarter, seasonally adjusted and annualised: `((GDPₜ / GDPₜ₋₁)⁴ − 1) × 100`. This
    is the headline growth figure Stats SA publishes.
  - Sector share: each sector's real value added ÷ total real GDP. Sectors don't add to exactly
    100% because GDP also includes taxes less subsidies on products.

## "What changed this month"
For every indicator the pipeline compares the latest value with the previous month and with
twelve months earlier, then writes a plain-English sentence. Each change is classed as:

| Class | Meaning | Examples |
|---|---|---|
| Positive | Good news for the economy | PMI up, retail sales up, inflation down, rand stronger |
| Negative | Bad news | Inflation up, rand weaker, activity down |
| Neutral | Policy settings, not good or bad in themselves | Repo rate, prime rate, real repo rate |

For exchange rates the sentence describes the **rand** ("the rand weakened against the US
dollar"), because a higher rand-per-dollar number means a weaker rand.

## Data model (star schema)
- `dim_date`: one row per month
- `dim_indicator`: one row per indicator (name, category, unit, SARB code, how it's aggregated)
- `fact_monthly`: one row per indicator per month
- `fact_gdp_quarterly`: one row per sector per quarter
- `latest_snapshot`: one row per indicator, holding the latest reading and its change

## Limitations
- Indicators are released on different schedules: daily rates are current, while CPI is about a month behind
  and GDP about two to three months. Each figure shows its own date.
- Historical values can be revised by the SARB or Stats SA; every refresh downloads full history,
  so revisions are picked up automatically.
- The Positive/Negative classification is a simple rule of thumb for presentation, not an economic forecast.
