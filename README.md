# Paraná roads rain risk

How much rain does it take to close a state road in Paraná, Brazil?

This project pulls rain-related road closures out of DER-PR bulletins published by the state news agency (AEN), places them on a map, joins each one with rainfall from the nearest INMET automatic weather station, and estimates the chance of a closure for a given amount of rain.

**Interactive dashboard:** [claude.ai/artifact/FjoFXysCVq9vJMv2DzRPKT](https://claude.ai/artifact/FjoFXysCVq9vJMv2DzRPKT): map of closures, risk by rain band, alert simulator, model comparison and every closure linked to its bulletin.

![Dashboard overview](docs/linkedin/01_overview.png)

## Main results

Model window: January 2023 to November 2026, 26 INMET stations, 23,118 station-days.

| Finding | Value |
|---|---|
| Rain closures found in the bulletins (2019–2026) | 74 |
| Median rain in the 72 h before a closure | 86 mm (ordinary day: 6.6 mm) |
| Chance of a closure nearby with 150 mm or more in 72 h | 8.0% per station-day |
| Closures that came after 50 mm or more in 72 h | 70% (that level is reached on about 10% of days) |
| Closures from October to December | 80% |
| Best model, leave-one-year-out AUC | Logistic regression on 72 h rain: 0.84 (gradient boosting: 0.71) |

## December 2026, from RPC

INMET's 2026 file ends on 30 November, so the December storms are outside the model. To cover them, `scripts/crawl_g1.py` lists RPC's reports on g1 Paraná for 1–20 December, and `scripts/build_rpc_december.py` keeps the facts as one row per item: date, road, place, what happened, deaths and any rain reading. The facts were read by hand, without copying the articles' wording or naming people. Each row links to its report and says whether DER-PR's bulletins cover the same road.

- 3 deaths on state roads damaged by rain: the PR-082 bridge collapse (9 Dec), a car that fell into a hole on the PR-468 (15 Dec, 74.4 mm since midnight per Simepar) and a landslide on the PR-482 (15 Dec).
- 3 total closures on the federal BR-487 (PRF), which DER-PR's bulletins do not cover.
- RPC's list of 13 December names seven state roads, five of them in the DER events. PR-485 is missing because the extractor drops bulletins whose title mentions works.

## Pipeline

| Step | Script | Output |
|---|---|---|
| List every article in the AEN infrastructure section | `scripts/crawl_aen.py` | `data/raw/aen_infra_links.csv` |
| Download bulletin candidates and parse list entries | `scripts/extract_bulletins.py` | `data/raw/articles/`, `data/interim/entries.csv` |
| Sentence-level closure extraction, grouped into events (same road, < 30 days) | `scripts/extract_events.py` | `data/interim/mentions.csv`, `data/processed/events.csv` |
| Place each event on the municipality its bulletin names | `scripts/geocode_events.py` | `data/processed/events_geo.csv` |
| Download INMET yearly hourly archives (Paraná stations only) | `scripts/get_inmet.sh` | `data/raw/inmet/` |
| Daily rain per station (local day, at least 20 valid hours) | `scripts/build_rain.py` | `data/processed/rain_daily.csv` |
| Join, risk bands, alert thresholds and models | `scripts/rain_threshold.py` | `outputs/` |
| Files for the dashboard | `scripts/export_dashboard.py` | `outputs/dashboard/` |
| December 2026 reports from RPC (g1 Paraná) | `scripts/crawl_g1.py`, `scripts/build_rpc_december.py` | `outputs/dashboard/rpc_december.json` |

```bash
python scripts/crawl_aen.py Infraestrutura-e-Logistica data/raw/aen_infra_links.csv
python scripts/extract_bulletins.py data/raw/aen_infra_links.csv data/raw/articles data/interim/entries.csv
python scripts/extract_events.py data/raw/articles data/interim/mentions.csv data/processed/events.csv
python scripts/geocode_events.py data/interim/mentions.csv data/processed/events.csv data/external/municipios.csv data/processed/events_geo.csv
sh scripts/get_inmet.sh 2019 2020 2021 2022 2023 2024 2025 2026
python scripts/build_rain.py data/raw/inmet data/processed/rain_daily.csv data/processed/stations.csv
python scripts/rain_threshold.py data/processed outputs
PR_GEOJSON=path/to/br_pr.json python scripts/export_dashboard.py
```

`data/raw/` is not versioned. The crawler and the INMET script rebuild it.

## Method notes

- **Unit of analysis:** a station-day. It is positive when a rain closure within 80 km is attached to that station (nearest station with data) on the bulletin day.
- **Rain windows:** each window takes the larger of the one ending on the bulletin day and the one ending the day before, because bulletins usually come out the morning after a storm.
- **Validation:** each year is held out in turn, the model is trained on the other years and scored on the held-out one.
- **Excluded closures:** articles announcing planned works, rock blasting or postponed closures are not counted as rain closures.

## Limits

- The bulletins cover the closures that DER-PR chose to publish, so the probabilities are a floor, not an exact rate.
- The station network is sparse. A storm can hit a road and miss a station 50 km away.
- River floods respond to rain across the whole basin, days earlier. A 72 h station total does not capture that.
- December 2026 closures are in the event list but not in the model: INMET's 2026 file ends on 30 November, and its API needs a personal token.
- This is a historical analysis, not a road status service. For current conditions, use DER-PR's official channels.

## Sources

- Agência Estadual de Notícias do Paraná: DER-PR road bulletins
- INMET: historical hourly data from automatic stations (portal.inmet.gov.br)
- RPC / g1 Paraná: news reports for December 2026 (facts only, each linked)
- Municipality coordinates: [kelvins/municipios-brasileiros](https://github.com/kelvins/municipios-brasileiros) (Alto Paraíso, PR, corrected by hand: the file places it in the southwest)
- State outline: [giuliano-oliveira/geodata-br-states](https://github.com/giuliano-oliveira/geodata-br-states)

## Author

Kenny Yusimy Garcia Angarita, Data Analyst · [LinkedIn](https://www.linkedin.com/in/kennyyusimygarciaangarita/)
