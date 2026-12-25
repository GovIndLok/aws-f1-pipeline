# Project Timeline & Development Phases

> **AI Usage Disclosure:**
> - **Phase 1** (core historical dbt/Athena pipeline, Medallion models, seeds, tests, and initial documentation) was **completely hand-written** without AI-generated code.
> - **Phase 2** (Jolpica API ingestion integration, Glue/Athena `raw/api/` wiring, parallel `bronze_api` / `silver_api` models, Gold layer unification, mart fixes, and updated docs) was **implemented with AI assistance**.

---

## Phase Overview

```mermaid
flowchart LR
    P1["Phase 1<br/>Historical System & Docs<br/>(Hand-written · Done)"]
    P2["Phase 2<br/>API Pipeline Integration<br/>(AI-assisted · Done)"]
    P3["Phase 3<br/>Backfill & Hardening<br/>(Next)"]
    P4["Phase 4<br/>Automation, Quality & Observability<br/>(Planned)"]

    P1 --> P2 --> P3 --> P4
```

| Phase | Scope | Authorship | Status |
| :--- | :--- | :--- | :--- |
| **Phase 1** | Core historical AWS Athena + dbt Medallion pipeline (`f1dev` → `bronze` → `silver` → `gold`), seeds, tests, and initial docs | **Hand-written** | **Done** |
| **Phase 2** | Jolpica API integration (`raw/api/`), S3 cleanup, Glue `f1dev_api` + crawler, parallel `bronze_api` & `silver_api` models, unified Gold dimensions/facts/marts, and documentation | **AI-assisted** | **Done** |
| **Phase 3** | Full-season backfill (`2025` remaining rounds & future seasons), handling historical/API edge cases, and mart refinements | Planned | **Next** |
| **Phase 4** | Complete automation, data quality expansion, and observability improvements | Planned | **Planned** |

---

## Phase 1 — Core Historical System & Documentation *(Hand-written · Done)*

- Migrated the Formula 1 Medallion architecture from Databricks to **AWS S3 + AWS Glue + Amazon Athena + dbt Core (`dbt-athena`)**.
- Configured `f1_athena/models/source/source.yml` (`source` → `awsdatacatalog.f1dev`) with 13 historical Ergast tables.
- Built 13 `bronze_*` models, 14 `silver_*` models (including `silver_driver_num` and constructor lineage enrichment via `seed_constructor_lineage.csv`), and static `status.csv` seed.
- Built the Gold Star Schema: 4 dimensions (`dim_circuits`, `dim_constructors`, `dim_drivers`, `dim_races`), 4 facts (`fct_results`, `fct_qualifyings`, `fct_pit_stops`, `fct_lap_times`), and 2 marts (`mart_constructors_season_stats`, `mart_drivers_season_stats`).
- Added custom schema macro (`macros/generate_schema.sql`), dbt tests across all layers, and initial `README.md` documentation.

---

## Phase 2 — Jolpica API Pipeline Integration *(AI-assisted · Done)*

> **Disclosure:** AI assistance was used during Phase 2 to implement and verify the API integration, dbt models, Glue/Athena setup, bug fixes, and documentation updates described below.

- **API Ingestion & S3 (`raw/api/`):**
  - Covered all **13** Jolpica Ergast-compatible API datasets in `glue_scripts/fastf1-ingestion.py` via `lambda_handler(event, context)` and `glue_scripts/test_event.json`.
  - Verified `f1-project-data-bucket` in `ap-south-1` (versioning `Suspended`) and removed 72 stale object versions / delete markers under `raw/api/`.
  - Ingested **2025 Rounds 1–3** (including Round 2 Sprint data so all 13/13 dataset paths are populated in S3).
- **Glue Catalog & Athena Wiring:**
  - Added `raw_api` source (`awsdatacatalog.f1dev_api`, 13 tables) to `f1_athena/models/source/source.yml`.
  - Created Glue database `f1dev_api` and crawler `f1-api-crawler` (`TableLevelConfiguration: 4`), registering all 13/13 tables with `partition_0` (season) and `partition_1` (round).
  - Verified `dbt debug`, `dbt ls --resource-type source`, and live Athena queries against `raw_api`.
- **Parallel API Bronze & Silver Layers:**
  - Built 13 `bronze_api` models and 13 `silver_api` models (`_loaded_at DESC` deduplication, type casting, `status` lookup, `seed_constructor_lineage` dedup/enrichment, `milliseconds` and `q*_sec` parsing) with 50 passing data tests.
- **Gold Layer Unification & Mart Fixes:**
  - Unified `dim_circuits`, `dim_constructors`, `dim_drivers`, and `dim_races` (reusing historical IDs and generating deterministic IDs for new API entities like 2025 drivers/races).
  - Unified `fct_results`, `fct_qualifyings`, `fct_pit_stops`, and `fct_lap_times` (all 57/57 dimension + fact build/test checks passing; `"Lapped"` fallback for `finishStatus`).
  - Fixed `mart_constructors_season_stats` season-level `GROUP BY` (removing `raceId`) and excluded pit-lane `0` starts from `avgStartPosition` in `mart_drivers_season_stats` (`PASS=21 WARN=3 ERROR=0`).
  - Removed obsolete `glue_scripts/Updating Glue Script.md`.

---

## Phase 3 — Backfill & Edge-Case Hardening *(Next)*

- [ ] Backfill the rest of the `2025` season (and subsequent seasons) into `s3://f1-project-data-bucket/raw/api/`.
- [ ] Re-run `f1-api-crawler` and validate `dbt build` after full-season ingestion.
- [ ] Review and refine the 3 expected mart warnings (`totalPodiums > totalRaces` on constructor-seasons where both cars finish on the podium, plus null-year rows for entities with zero race starts).
- [ ] Decide whether to expose `sprint_results`, `driver_standings`, `constructor_standings`, and `constructor_results` in the Gold layer as new facts/marts.

---

## Phase 4 — Complete Automation, Data Quality & Observability *(Planned)*

### Automation & Orchestration
- [ ] **Deploy Ingestion Lambda:** Package `glue_scripts/fastf1-ingestion.py` (with `pandas`, `requests`, and `boto3` layer) to AWS Lambda in `ap-south-1`.
- [ ] **Event-Driven Scheduling:** Use **Amazon EventBridge** (race-weekend schedule) and/or **AWS Step Functions** to orchestrate: `Lambda Ingestion → Glue Crawler → dbt build`.
- [ ] **CI/CD Pipelines:** Add GitHub Actions workflows for SQL linting (`sqlfluff`), dbt compilation/parse checks, and automated testing on PRs.

### Data Quality Improvements
- [ ] Expand dbt tests for **schema drift**, **row-count anomaly detection**, and **freshness checks** (`dbt source freshness` on `raw_api` using `_loaded_at`).
- [ ] Add explicit accepted-values / range checks on API-specific fields (`statusText`, `finishPosition`, `points`, timing conversions).
- [ ] Standardize `status` seed coverage (e.g., mapping Jolpica `"Lapped"` cleanly if desired alongside `"+N Laps"`).

### Observability & Alerting
- [ ] **Structured Logging & Metrics:** Emit structured JSON logs and CloudWatch metrics from `fastf1-ingestion.py` (rows ingested per dataset, `429` retry counts, skipped datasets, runtime).
- [ ] **Alerting:** Configure **CloudWatch Alarms + SNS** notifications for failed Lambda runs, failed Glue crawls, and failed `dbt test` runs.
- [ ] **Run Artifacts & Cost Visibility:** Persist dbt `run_results.json` / `manifest.json`, publish `dbt docs` statically, and monitor Athena bytes scanned per layer.
