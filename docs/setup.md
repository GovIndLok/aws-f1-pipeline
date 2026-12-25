# Setup & Operational Guide

This guide walks through setting up the AWS infrastructure, Python environment, historical & API data ingestion, Glue Catalog, and dbt Core (`dbt-athena`) to run the pipeline end-to-end.

---

## 1. Prerequisites

- **AWS CLI v2:** This project is configured to use **`ap-south-1`**, though you are free to choose whichever AWS region fits your preference.
- **AWS Authentication:** Using `aws login` is the recommended way to authenticate and work with AWS from the terminal. See the [AWS CLI authentication guide](https://docs.aws.amazon.com/cli/latest/userguide/cli-chap-authentication.html) for more details and alternate supported ways to authenticate. The key requirement is that your configured AWS identity has the appropriate IAM permissions for **S3**, **AWS Glue**, and **Amazon Athena**.
- **Python 3.11+** and **`uv`**

---

## 2. Local Python Environment

```bash
git clone https://github.com/GovIndLok/aws-f1-pipeline.git
cd aws-f1-pipeline

# Install all project dependencies (dbt-core, dbt-athena, boto3, botocore[crt], pandas, requests)
uv sync

# Activate the virtual environment
source .venv/bin/activate
```

---

## 3. AWS Infrastructure Setup

### Resource Naming Conventions
When reproducing this project, choose your own globally unique or environment-appropriate names wherever placeholders are shown. The table below distinguishes between **placeholders**, **defaults expected by the codebase**, and **names used in our current deployment** (shown for reference only):

| Resource | Placeholder / Default | Current Deployment (Reference) | Notes |
| :--- | :--- | :--- | :--- |
| **AWS Region** | `<your-region>` | `ap-south-1` | Any supported AWS region works. |
| **Raw Data Bucket** | `<your-raw-data-bucket>` | `f1-project-data-bucket` | Globally unique S3 bucket name. |
| **Athena Staging Bucket** | `<your-athena-staging-bucket>` | `f1-athena-dev` | Recommended as its own bucket; shared in current deployment. |
| **dbt Output Bucket** | `<your-dbt-data-bucket>` | `f1-athena-dev` | Recommended as its own bucket; shared in current deployment. |
| **Glue Databases** | `f1dev`, `f1dev_api` *(code defaults)* | `f1dev`, `f1dev_api` | Expected by `f1_athena/models/source/source.yml`; if renamed, update `schema:` there. |
| **API Glue Crawler** | `<your-api-crawler-name>` | `f1-api-crawler` | Any crawler name works. |
| **Historical Glue Crawler** | `<your-historical-crawler-name>` | `f1-dev-crawler` | Any crawler name works. |
| **Glue Crawler IAM Role** | `<your-glue-crawler-iam-role>` | `GlueAccessS3` | Needs S3 prefix read + Glue Data Catalog permissions. |
| **dbt Default Schema** | `<your-default-schema>` | `f1_athena_dev` | Layer schemas (`bronze`, `silver`, `gold`, etc.) are set by `macros/generate_schema.sql`. |

### S3 Buckets (Recommended: 3 Buckets · Current Deployment: 2 Buckets)
While our **current deployment uses two S3 buckets** (sharing one bucket for Athena query staging and dbt Parquet output under separate prefixes), the **recommended configuration is three separate buckets** so raw source data, Athena query results, and dbt Parquet outputs are isolated independently:

| Purpose | Recommended Configuration (3 Buckets) | Current Deployment (2 Buckets) |
| :--- | :--- | :--- |
| **Raw Ingestion & Source Data** | `s3://<your-raw-data-bucket>/raw/dataset/<table>/` & `raw/api/...` | `s3://f1-project-data-bucket/raw/dataset/` & `raw/api/...` |
| **Athena Query Results / Staging** | `s3://<your-athena-staging-bucket>/staging/` | `s3://f1-athena-dev/staging/` |
| **dbt Parquet Table Outputs** | `s3://<your-dbt-data-bucket>/data/` | `s3://f1-athena-dev/data/` |

> **Note:** Although our current deployment uses a separate S3 bucket for raw source data while Athena query results and dbt-generated Parquet outputs share `f1-athena-dev` under separate prefixes (`/staging/` and `/data/`), these storage locations can be separated independently (via `s3_staging_dir` and `s3_data_dir` in `~/.dbt/profiles.yml`). All configured buckets must already exist, and your AWS IAM identity must have the appropriate permissions to access them.

### Glue Data Catalog Databases
By default, `f1_athena/models/source/source.yml` expects the database names `f1dev` and `f1dev_api`. You can use different names as long as you update the matching `schema:` entries in `source.yml`:

```bash
aws glue create-database --region <your-region> \
  --database-input '{"Name":"f1dev","Description":"F1 Data Catalog Database"}'

aws glue create-database --region <your-region> \
  --database-input '{"Name":"f1dev_api","Description":"F1 API Data Catalog Database (raw/api/)"}'
```

### Glue Crawler for `raw/api/`
Create and run a Glue Crawler (called `f1-api-crawler` in our deployment) with `TableLevelConfiguration: 4` so Glue registers one table per `<dataset_type>/` folder (with `partition_0` = season and `partition_1` = round). Replace `<your-api-crawler-name>` and `<your-glue-crawler-iam-role>` with your chosen crawler name and an IAM role that has permission to read the relevant S3 prefix and update the AWS Glue Data Catalog:

```bash
aws glue create-crawler --region <your-region> \
  --name <your-api-crawler-name> \
  --role <your-glue-crawler-iam-role> \
  --database-name f1dev_api \
  --description "Crawler for raw/api/ F1 Jolpica API datasets" \
  --targets '{"S3Targets":[{"Path":"s3://<your-raw-data-bucket>/raw/api/"}]}' \
  --configuration '{"Version":1.0,"Grouping":{"TableLevelConfiguration":4},"CreatePartitionIndex":true}'

aws glue start-crawler --region <your-region> --name <your-api-crawler-name>
```

> **Note:** Our original deployment uses the crawler name `f1-api-crawler` and IAM role name `GlueAccessS3`, but neither name is mandatory—any names work as long as the role has the required S3 and Glue Data Catalog permissions.

---

## 4. Historical Data Setup (Kaggle)

The historical Ergast CSV tables (`f1dev`) come from a Kaggle dataset (`<kaggle-dataset-url>`):

- **Option A — Manual upload (current method):** Download and extract the dataset CSVs from Kaggle, then upload each CSV into its matching table prefix at `s3://<your-raw-data-bucket>/raw/dataset/<table>/`.
- **Option B — Using Kaggle CLI (if installed and authenticated):**
  ```bash
  kaggle datasets download -d <kaggle-owner>/<kaggle-dataset> --unzip -p ./tmp_f1_dataset
  aws s3 cp ./tmp_f1_dataset/ s3://<your-raw-data-bucket>/raw/dataset/ --recursive
  ```

After uploading the historical CSVs, run your Glue Crawler targeting `s3://<your-raw-data-bucket>/raw/dataset/` to populate the `f1dev` database (your IAM identity and crawler role must have appropriate S3 and Glue permissions).

---

## 5. Running API Ingestion (`raw/api/`)

`glue_scripts/fastf1-ingestion.py` exposes an AWS Lambda entrypoint `lambda_handler(event, context)`. Running the file directly defaults `s3_bucket` to `""` (writing locally to `output/jolpica/`). To ingest directly to S3, pass `glue_scripts/test_event.json`:

```json
{
  "season": "2025",
  "round": 1,
  "s3_bucket": "<your-raw-data-bucket>",
  "s3_prefix": "raw/api/"
}
```

```bash
source .venv/bin/activate
python -c "import importlib.util, json; spec = importlib.util.spec_from_file_location('ingest', 'glue_scripts/fastf1-ingestion.py'); mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod); print(mod.lambda_handler(json.load(open('glue_scripts/test_event.json'))))"
```

- A regular race weekend writes **12** datasets (`sprint_results` is skipped if empty).
- A sprint weekend (e.g., `2025` Round `2`) writes all **13** datasets.
- After ingesting new rounds or seasons, re-run your API Glue Crawler (`<your-api-crawler-name>`; `f1-api-crawler` in our deployment) so Glue picks up new partitions.

---

## 6. dbt Configuration (`~/.dbt/profiles.yml`)

```yaml
f1_athena:
  target: dev
  outputs:
    dev:
      type: athena
      s3_staging_dir: s3://<your-athena-staging-bucket>/staging/
      s3_data_dir: s3://<your-dbt-data-bucket>/data/
      s3_data_naming: schema_table_unique
      region_name: <your-region>        # current deployment uses ap-south-1
      database: awsdatacatalog
      schema: <your-default-schema>     # current deployment uses f1_athena_dev
```

---

## 7. Running & Testing dbt

```bash
source .venv/bin/activate
cd f1_athena

# 1. Verify AWS / Athena connectivity
dbt debug

# 2. Load static seeds
dbt seed

# 3. Build and test the parallel API layers only
dbt build --select tag:api

# 4. Build and test the unified Gold layer
dbt build --select tag:dimensions tag:facts
dbt build --select tag:marts

# 5. Generate interactive dbt docs
dbt docs generate && dbt docs serve
```

---

## 8. Common Troubleshooting

| Issue | Likely Cause | Fix |
| :--- | :--- | :--- |
| `MissingDependencyException` for login credential provider | Environment not synced with `uv.lock` | Re-run `uv sync` (includes `botocore[crt]`). |
| `TABLE_NOT_FOUND` on `raw_api.*` | Crawler hasn't run or wrong Glue database | Run `aws glue start-crawler --name <your-api-crawler-name>` and verify tables in `f1dev_api` (or your configured `source.yml` schema). |
| Duplicate or per-round tables in `f1dev_api` | Missing `TableLevelConfiguration` | Configure crawler grouping with `"TableLevelConfiguration": 4` on `raw/api/`. |
| API HTTP `429` rate limit | Burst limit from Jolpica API | Expected; `fetch_json()` automatically backs off and retries up to 5 times. |
