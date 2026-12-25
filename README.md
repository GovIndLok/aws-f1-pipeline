# Formula 1 Data Pipeline (AWS Athena & dbt)

> **Migration Notice:** This repository is a serverless AWS migration of the original Formula 1 analytics platform built on Databricks: [GovIndLok/f1-dbt-analytics](https://github.com/GovIndLok/f1-dbt-analytics).

---

## Project Overview

This project is an end-to-end serverless Formula 1 analytics pipeline built on **Amazon S3**, **AWS Glue**, **Amazon Athena**, and **dbt Core (`dbt-athena`)**. It combines historical Ergast race data (through `2024`) with live/incremental race-weekend data from the **Jolpica Ergast-compatible API** (`2025` Rounds 1–3 currently ingested and verified) into a unified Gold Star Schema ready for BI and analytics.

At its default deployment, the pipeline runs in **`ap-south-1`** and materializes:
- **63** dbt models across parallel Bronze/Silver layers and a unified Gold layer
- **26** Glue-cataloged sources (`13` historical + `13` API)
- **2** static dbt seeds (`status`, `seed_constructor_lineage`)
- **174** dbt data tests (`not_null`, `unique`, `unique_combination_of_columns`, `relationships`, `accepted_range`)

---

## Dual Pipeline Setup (High-Level Overview)

Rather than forcing live API data into the legacy historical CSV format at ingestion, the project runs **two independent pipelines** at the start and unifies them at the **Gold** layer:

1. **Historical Pipeline (`source` → `bronze` → `silver`)**
   - Reads historical Ergast CSV dumps (seasons through `2024`) cataloged in Glue database `f1dev`.
   - Builds `13` `bronze_*` and `14` `silver_*` models (including `silver_driver_num` and constructor lineage enrichment).
2. **API Pipeline (`raw_api` → `bronze_api` → `silver_api`)**
   - Fetches all `13` datasets from `https://api.jolpi.ca/ergast/f1` via `glue_scripts/fastf1-ingestion.py` (`lambda_handler`), writes partitioned CSVs to `raw/api/`, and catalogs them in Glue database `f1dev_api`.
   - Builds `13` `bronze_api_*` and `13` `silver_api_*` models independently (`_loaded_at DESC` deduplication, type casting, `status` lookup, lineage enrichment, timing parsing), keeping natural slugs (`circuitRef`, `constructorRef`, `driverRef`) and `(season, race_round)` / `(year, round)` intact.
3. **Unified Gold Layer (`gold`)**
   - Combines historical and API Silver layers into **4 dimensions**, **4 facts**, and **2 season-stats marts**.
   - Reuses existing integer surrogate IDs for known entities and assigns deterministic `MAX(id) + ROW_NUMBER()` IDs for unseen API entities (such as `2025` rookies and races).

---

## Architectural Overview

```mermaid
flowchart TD
    HistS3["Amazon S3<br/>raw/dataset/ (Historical CSVs)"]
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

    GoldDim["gold dimensions (4)<br/>dim_circuits, dim_constructors<br/>dim_drivers, dim_races"]
    GoldFact["gold facts (4)<br/>fct_results, fct_qualifyings<br/>fct_pit_stops, fct_lap_times"]
    GoldMart["gold marts (2)<br/>mart_constructors_season_stats<br/>mart_drivers_season_stats"]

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

Historical CSVs and Jolpica API data are ingested, stored, cataloged, and cleaned **separately** in their own Glue databases and Bronze/Silver layers. This isolation ensures API schema differences (string slugs, ingestion metadata, missing `milliseconds`, `"Lapped"` statuses) never break the historical pipeline. Only at the **Gold** layer are both Silver streams merged into a single analytics-ready Star Schema with consistent surrogate keys.

---

## Tech Stack

| Category | Technology | Role |
| :--- | :--- | :--- |
| **Cloud Storage** | Amazon S3 | Raw CSV landing zones (`raw/dataset/`, `raw/api/`), Athena staging, and Parquet table storage. |
| **Data Catalog** | AWS Glue Data Catalog & Crawlers | Schema discovery and table metadata (`f1dev`, `f1dev_api`, Medallion databases). |
| **Query Engine** | Amazon Athena | Serverless SQL execution engine powering dbt transformations and ad-hoc analytics. |
| **Transformation & Testing** | dbt Core (`dbt-core`, `dbt-athena`, `dbt_utils`) | Modular SQL modeling, lineage, seeds, and automated data quality tests. |
| **Ingestion** | Python (`fastf1-ingestion.py`), `requests`, `pandas`, `boto3` | Lambda-compatible Jolpica API client with pagination, `429` retry/backoff, and S3 writer. |
| **Environment Management** | `uv` (`pyproject.toml`, `uv.lock`) | Reproducible Python 3.11+ virtual environment setup (`uv sync`). |

---

## AWS Resources & Default Configuration

| Resource / Setting | Current Configuration |
| :--- | :--- |
| **AWS Region** | `ap-south-1` |
| **Data Catalog** | `awsdatacatalog` |
| **Raw Ingestion Bucket** | `f1-project-data-bucket` (versioning `Suspended`) |
| **Historical S3 Path** | `s3://f1-project-data-bucket/raw/dataset/` *(and legacy `bronze/dataset/` referenced by `f1-dev-crawler`)* |
| **API S3 Path** | `s3://f1-project-data-bucket/raw/api/<dataset_type>/<season>/[<round>/]<dataset_type>.csv` |
| **Athena Staging / dbt Data Bucket** | `s3://f1-athena-dev/staging/` & `s3://f1-athena-dev/data/` (`s3_data_naming: schema_table_unique`) |
| **Athena Workgroup** | `primary` |
| **Glue Databases** | `f1dev`, `f1dev_api`, `bronze`, `bronze_api`, `silver`, `silver_api`, `seeds`, `gold` |
| **Glue Crawlers** | `f1-api-crawler` (role: `GlueAccessS3`, `TableLevelConfiguration: 4` → `f1dev_api`), `f1-dev-crawler` (role: `GlueAccessS3` → `f1dev`) |
| **Sample Event Payload** | `glue_scripts/test_event.json` (`season: "2025"`, `round: 1`, `s3_bucket: "f1-project-data-bucket"`, `s3_prefix: "raw/api/"`) |

---

## Currently Implemented Features vs. Future Scope

### Currently Implemented
- **Jolpica API ingestion (13/13 datasets):** `seasons`, `circuits`, `constructors`, `drivers`, `races`, `results`, `sprint_results`, `qualifying`, `pit_stops`, `lap_times`, `driver_standings`, `constructor_standings`, `constructor_results` — tested and uploaded for **`2025` Rounds 1–3** (including Round 2 Sprint).
- **Glue Catalog integration:** `f1dev_api` database and `f1-api-crawler` registered all `13/13` tables cleanly with `partition_0` (season) and `partition_1` (round).
- **Parallel API dbt layers:** `13` `bronze_api` and `13` `silver_api` models built in Athena with `50` passing tests.
- **Unified Gold layer:** All `4` dimensions, `4` facts, and `2` season-stats marts built and verified end-to-end with historical + `2025` API data (`dim_*` & `fct_*`: `57/57` passed; `mart_*`: `PASS=21 WARN=3 ERROR=0`).
- **One-step Python environment:** All required dependencies (`dbt-core`, `dbt-athena`, `boto3`, `botocore[crt]`, `pandas`, `requests`) locked in `pyproject.toml` / `uv.lock`.

### Room for Improvement & Future Plans
The pipeline is functional end-to-end, but is **not yet fully automated or hardened for production**:
- **Backfill & Gold expansion (Phase 3):** Remaining `2025`+ rounds are not yet backfilled, expected mart warnings need refinement, and `sprint_results` / standings / `constructor_results` are not yet surfaced in Gold.
- **Automation, data quality & observability (Phase 4):** Lambda deployment, EventBridge/Step Functions scheduling, CI/CD, `dbt source freshness` / anomaly tests, structured CloudWatch metrics/alerting, and cost monitoring are planned next.

> **Disclosure:** Phase 1 (the original historical system and initial documentation) was completely hand-written. Phase 2 (Jolpica API integration, Glue/Athena wiring, parallel Bronze/Silver layers, Gold unification, mart fixes, and docs) was implemented with AI assistance. See [docs/timeline.md](docs/timeline.md) for details.

---

## Repository Structure

```text
├── docs/
│   ├── architecture.md            # Dual-pipeline architecture, Glue schemas, key strategy
│   ├── setup.md                   # AWS, Glue, ingestion, and dbt setup guide
│   └── timeline.md                # Phases 1–4 timeline & AI-usage disclosure
├── glue_scripts/
│   ├── fastf1-ingestion.py        # AWS Lambda-compatible Jolpica API ingestion (13 datasets)
│   └── test_event.json            # Sample event payload (season, round, s3_bucket, s3_prefix)
├── f1_athena/
│   ├── dbt_project.yml            # dbt configuration (bronze/silver + bronze_api/silver_api + gold)
│   ├── packages.yml               # dbt package dependencies (dbt_utils)
│   ├── macros/
│   │   └── generate_schema.sql    # Custom schema naming macro
│   ├── models/
│   │   ├── source/source.yml      # Glue sources: `source` (f1dev) & `raw_api` (f1dev_api)
│   │   ├── bronze/                # Historical Bronze models (13)
│   │   ├── bronze_api/            # Parallel API Bronze models (13)
│   │   ├── silver/                # Historical Silver models (14)
│   │   ├── silver_api/            # Parallel API Silver models (13)
│   │   └── gold/                  # Unified Star Schema (4 dims, 4 facts, 2 marts)
│   └── seeds/                     # status.csv, seed_constructor_lineage.csv
├── pyproject.toml                 # Python dependencies (uv sync)
├── uv.lock                        # Locked dependency versions
└── README.md                      # Project overview (this file)
```

---

## Documentation

| Document | Contents |
| :--- | :--- |
| **[docs/architecture.md](docs/architecture.md)** | Detailed dual-pipeline architecture, Glue databases & tables, surrogate-key merge strategy, and verified Gold row counts. |
| **[docs/setup.md](docs/setup.md)** | Step-by-step setup guide for `uv`, AWS S3/Glue, `f1-api-crawler`, `test_event.json` ingestion, `~/.dbt/profiles.yml`, dbt commands, and troubleshooting. |
| **[docs/timeline.md](docs/timeline.md)** | Project timeline across Phases 1–4, current status, future roadmap, and Phase 2 AI-usage disclosure. |
