# Methodology

## Scope and source

The sample covers Gujarat, Karnataka, Maharashtra, and Tamil Nadu from calendar year 2023 through 2025. Firecrawl retrieved the VAHAN Public Dashboard’s annual registration chart data on 16 December 2026. Each state has the same date range, Two Wheeler category group, and regional transport office coverage for both series. The filters include active compliant and non-compliant records and exclude archived records. [VAHAN Public Dashboard](https://analytics.parivahan.gov.in/analytics/publicdashboard/vahan) · [Query and response snapshot](../data/vahan_source.json)

The battery-electric count combines VAHAN’s `ELECTRIC(BOV)` and `PURE EV` fuel labels and excludes hybrids. The all-fuel denominator uses every reported two-wheeler fuel type. A row represents an aggregated state and calendar year. The analysis checks for duplicate or missing state-year-series combinations and verifies that every denominator is positive and at least as large as its numerator.

The published outputs use the original December 16 snapshot. The exact retrieval filters and comparison with the December 17 follow-up are documented in the [verification notes](verification.md).

## Metrics

| Metric | Calculation |
| --- | --- |
| Electric volume | Battery-electric two-wheeler registrations |
| Electric share | Electric volume divided by all two-wheeler registrations in the same state and year |
| Electric volume growth | Current-year electric volume divided by prior-year volume, minus one |
| Share change | Current-year electric share minus prior-year share, expressed in percentage points |

The first year has blank growth and share-change fields because the snapshot starts in 2023.

## Scoring and sensitivity

The score compares the four states using 2025 electric volume, 2025 electric share, and electric volume growth from 2024 to 2025. Each input is scaled from 0 to 1 using the sample minimum and maximum. If all states tie on a metric, each receives 0.5 for that metric. The weighted sum is multiplied by 100. Tied scores share the same rank.

| Scenario | Electric volume | Electric share | Electric growth | First | Second |
| --- | ---: | ---: | ---: | --- | --- |
| Balanced | 40% | 35% | 25% | Karnataka | Maharashtra |
| Volume-first | 60% | 25% | 15% | Maharashtra | Karnataka |
| Adoption-first | 25% | 55% | 20% | Karnataka | Maharashtra |

The state selection and weights are analyst choices. Gujarat scores zero because it has the lowest value in the sample for all three 2025 inputs. Each score is relative to these four states and can change if the comparison set or weights change. [Full scores and rankings](../data/market_shortlist.csv)

## Decision limits

Registrations measure observed uptake within VAHAN’s coverage. The dataset does not measure dealer margins, unmet demand, servicing costs, or future sales. The score is a way to prioritize pilot diligence. A launch decision needs city-level comparisons and commercial validation.
