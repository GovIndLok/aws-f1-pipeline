# Architecture Overview

This project runs **two parallel ingestion & transformation pipelines** on AWS (S3, AWS Glue, Amazon Athena, dbt Core) that unify at the **Gold** layer:

1. **Historical Pipeline (`source` → `bronze` → `silver`)**: Reads historical Ergast CSV dumps cataloged in Glue database `f1dev` (seasons through `2024`).
2. **Live / Incremental API Pipeline (`raw_api` → `bronze_api` → `silver_api`)**: Ingests race-by-race data from the Jolpica Ergast-compatible API into `s3://f1-project-data-bucket/raw/api/` (cataloged in Glue database `f1dev_api`), keeping natural slugs and ingestion metadata intact until the Gold merge.

---

## System Diagram

```mermaid
flowchart TD
    HistS3["Amazon S3<br/>Historical CSVs"]
    HistGlue["AWS Glue Catalog<br/>f1dev (13 tables)"]
    Bronze["dbt bronze<br/>13 models"]
    Silver["dbt silver<br/>14 models"]

    API["Jolpica F1 API<br/>api.jolpi.ca/ergast/f1"]
    Ingest["fastf1-ingestion.py<br/>AWS Lambda Handler"]
    ApiS3["Amazon S3<br/>raw/api/&lt;dataset&gt;/&lt;season&gt;/[&lt;round&gt;/]"]
    Crawler["AWS Glue Crawler<br/>f1-api-crawler (level 4)"]
    ApiGlue["AWS Glue Catalog<br/>f1dev_api (13 tables)"]
    BronzeApi["dbt bronze_api<br/>13 models"]
    SilverApi["dbt silver_api<br/>13 models"]

    Seeds["dbt seeds<br/>status, seed_constructor_lineage"]

    GoldDim["gold dimensions<br/>dim_circuits, dim_constructors<br/>dim_drivers, dim_races (4)"]
    GoldFact["gold facts<br/>fct_results, fct_qualifyings<br/>fct_pit_stops, fct_lap_times (4)"]
    GoldMart["gold marts<br/>mart_constructors_season_stats<br/>mart_drivers_season_stats (2)"]

    HistS3 --> HistGlue --> Bronze --> Silver
    API --> Ingest --> ApiS3 --> Crawler --> ApiGlue --> BronzeApi --> SilverApi
    Seeds --> Silver
    Seeds --> SilverApi
    Seeds --> GoldFact

    Silver --> GoldDim
    SilverApi --> GoldDim
    Silver --> GoldFact
    SilverApi --> GoldFact
    GoldDim --> GoldFact
    GoldDim --> GoldMart
    GoldFact --> GoldMart
```

---

## Glue Catalog Databases & dbt Layers

| Glue Schema | Purpose | Models / Tables | Notes |
| :--- | :--- | :---: | :--- |
| **`f1dev`** | Historical source (`source`) | 13 | External tables covering historical Ergast CSVs (up to `2024`). |
| **`f1dev_api`** | API source (`raw_api`) | 13 | Crawled by `f1-api-crawler` from `s3://f1-project-data-bucket/raw/api/` with `TableLevelConfiguration: 4` (`partition_0` = season, `partition_1` = round). |
| **`bronze`** | Historical Bronze | 13 | Direct reads from `f1dev`. |
| **`bronze_api`** | API Bronze | 13 | Direct reads from `f1dev_api` (tagged `bronze_api`, `api`). |
| **`silver`** | Historical Silver | 14 | Cleansed historical entities/facts + `silver_driver_num`. |
| **`silver_api`** | API Silver | 13 | Deduplicated by `_loaded_at DESC`, type-cast, `status` lookup, `seed_constructor_lineage` enrichment, timing conversions (`milliseconds` / `q*_sec`). Preserves natural slugs (`circuitRef`, `constructorRef`, `driverRef`) and `(season, race_round)` / `(year, round)`. |
| **`seeds`** | Static seeds | 2 | `status.csv`, `seed_constructor_lineage.csv`. |
| **`gold`** | Unified Star Schema | 10 | **4 Dimensions** (`dim_circuits`, `dim_constructors`, `dim_drivers`, `dim_races`), **4 Facts** (`fct_results`, `fct_qualifyings`, `fct_pit_stops`, `fct_lap_times`), **2 Marts** (`mart_constructors_season_stats`, `mart_drivers_season_stats`). |

---

## Gold Layer Merge & Surrogate Key Strategy

Because the Jolpica API returns string slugs (`circuitId`, `constructorId`, `driverId`) and lacks global integer surrogate IDs, the Gold layer handles unification deterministically:

- **Dimensions (`dim_*`)**:
  - Reuse all historical integer IDs (`circuitId`, `constructorId`, `driverId`, `raceId`) whenever the natural key (`circuitRef`, `constructorRef`, `driverRef`, `(year, round)`) matches historical Silver.
  - Assign `COALESCE(MAX(id), 0) + ROW_NUMBER()` to new API entities (e.g., 2025 rookies such as Andrea Kimi Antonelli and 2025 races).
  - Deduplicate `silver_constructors` on `constructorId` to resolve `sauber`'s two historical stints in `seed_constructor_lineage.csv`.
  - Cast historical `silver_races.raceDate` to `DATE` so it unions cleanly with `silver_api_races.raceDate`.
- **Facts (`fct_*`)**:
  - Union historical `silver_*` rows with `silver_api_*` rows mapped through the unified `dim_races`, `dim_drivers`, and `dim_constructors` tables.
  - Generate non-colliding `resultId` and `qualifyId` values for API rows above the historical maximums.
  - Handle API status strings not present in `seeds/status.csv` (such as `"Lapped"`) by falling back to `r.statusText` so `finishStatus` is never null.
- **Marts (`mart_*`)**:
  - `mart_constructors_season_stats` aggregates by `(constructorId, year)`.
  - `mart_drivers_season_stats` computes `avgStartPosition` using `NULLIF(startPosition, 0)` so pit-lane starts (`0`) do not distort average grid positions.

---

## Verified Current Row Counts (Historical + 2025 Rounds 1–3)

| Gold Table | Rows |
| :--- | ---: |
| `dim_circuits` | 77 |
| `dim_constructors` | 212 |
| `dim_drivers` | 865 |
| `dim_races` | 1,128 |
| `fct_results` | 26,728 |
| `fct_qualifyings` | 10,554 |
| `fct_pit_stops` | 11,499 |
| `fct_lap_times` | 592,126 |
| `mart_constructors_season_stats` | 1,122 |
| `mart_drivers_season_stats` | 3,232 |
