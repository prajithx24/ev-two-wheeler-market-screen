# Electric two-wheeler market screening in India

**Where should an electric two-wheeler retailer assess its next pilot?** This business analysis compares Gujarat, Karnataka, Maharashtra, and Tamil Nadu using three complete years of VAHAN registrations, 2023–2025. The four states recorded **582,387 battery-electric two-wheeler registrations in 2025**.

**Recommendation.** Advance **Karnataka and Maharashtra** to pilot diligence. Karnataka led on electric share, while Maharashtra led on electric volume. Both stayed in the top two under all three scoring scenarios. Tamil Nadu had the fastest year-over-year growth and ranked third.

![Chart preview showing electric registration share from 2023 to 2025 and the 2025 market screening scores for four Indian states](dashboard_preview.png)

## 2025 results

| Balanced rank | State | Electric registrations | Electric share | Volume growth vs. 2024 | Score / 100 |
| ---: | --- | ---: | ---: | ---: | ---: |
| 1 | Karnataka | 170,814 | 12.67% | +9.85% | 80.4 |
| 2 | Maharashtra | 216,176 | 9.42% | +2.87% | 72.5 |
| 3 | Tamil Nadu | 136,461 | 8.32% | +18.96% | 61.9 |
| 4 | Gujarat | 58,936 | 4.12% | −9.25% | 0.0 |

The balanced score weights electric volume at 40%, electric share at 35%, and electric volume growth at 25%. Karnataka leads the balanced and adoption-first scenarios. Maharashtra leads the volume-first scenario. A pilot decision would also require city-level evidence on dealer coverage, competition, service capacity, and unit economics. [Methodology and data definitions](docs/methodology.md)

The results use a dated VAHAN snapshot. A follow-up retrieval of the same eight queries found changes of up to 10 registrations across the 24 counts. Every state kept the same rank in all three scenarios. [Verification, direct source links, and worked example](docs/verification.md)

## Explore the project

| Artifact | What it contains |
| --- | --- |
| [Python analysis](analysis.py) | Source validation, KPI calculations, scenario scoring, and chart generation |
| [Power BI report](<PowerBI/EV Market Screen.pbip>) | Two editable pages covering adoption trends and the market shortlist |
| [Registration data](data/registrations.csv) | Twelve state-year observations with counts, shares, and growth |
| [Scenario results](data/market_shortlist.csv) | 2025 metrics, scores, and ranks for all three weightings |
| [Source snapshot](data/vahan_source.json) | Eight public VAHAN queries and their response rows, retrieved with Firecrawl |
| [Verification script](verify_data.py) | Checks saved counts, derived metrics, and scenario ranks against the dated captures |

On the **Adoption trends** page, the State slicer filters both charts and the registration table. The **Market shortlist** page compares ranks across all three weighting scenarios. Open the `.pbip` in Power BI Desktop with its adjacent report and semantic model folders. If a fresh copy shows an incomplete-data banner, select **Refresh now** to load the embedded snapshot. Both pages and the slicer were verified in Power BI Desktop.

## Run the analysis

From the repository root, install the dependencies and run the analysis. The script reads the included snapshot and regenerates both CSVs and the chart preview. It can run offline once the dependencies are installed.

```sh
python -m pip install -r requirements.txt
python analysis.py
```

Use `python build_power_bi.py` to regenerate the Power BI project from the same snapshot. The builder overwrites the project files it manages, so preserve any separate Power BI Desktop edits beforehand.

The Ministry of Road Transport & Highways publishes the source data. [VAHAN Public Dashboard](https://analytics.parivahan.gov.in/analytics/publicdashboard/vahan)
