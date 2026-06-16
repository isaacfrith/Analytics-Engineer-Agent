# Skill: Add Data Source

## Purpose
Walk the user through adding a complete new data source to the pipeline —
from extraction script through to production-ready dbt mart tables.

## When to Use
When the user says something like:
- "Add Stripe as a data source"
- "I want to ingest data from the HubSpot API"
- "Set up a new pipeline for Salesforce"
- "Add a new data source"

## Step-by-Step Procedure

### Step 1 — Understand the Source

Ask the user for:
1. **Source name** (e.g. `stripe`, `hubspot`, `salesforce`)
2. **API documentation URL** or a description of the data
3. **Authentication method** (API key, OAuth, basic auth)
4. **Refresh strategy** (full refresh or incremental — prefer incremental)
5. **Key entities** (e.g. "charges", "customers", "invoices")

If the user provides API docs, read them with the file tool or ask for
a summary. Identify the endpoints, rate limits, and pagination strategy.

### Step 2 — Check Existing Schemas

Use the `databricks_schema_discovery` tool to check:
```
list_schemas
list_tables raw
```

Use the `dbt_manifest` tool to check:
```
list_models
list_sources
```

Confirm no conflict with existing sources.

### Step 3 — Generate the Extraction Script

Create these files using the file write tool:

```
01_extraction/<source_name>/main.py
01_extraction/<source_name>/requirements.txt
01_extraction/<source_name>/Dockerfile
```

**main.py conventions:**
- Use the `example_source/main.py` template as the base
- Fetch from the source API using `requests`
- Convert to Parquet using `pandas` + `pyarrow`
- Upload to S3: `s3://{S3_RAW_BUCKET}/raw/<source_name>/YYYY/MM/DD/HHMMSS.parquet`
- Add `_extracted_at` (UTC ISO timestamp) and `_source` metadata columns
- Use `os.environ` for all secrets (never hardcode)
- Handle pagination for APIs that return paginated results
- For incremental: accept `--since` CLI arg for the high watermark

**Dockerfile conventions:**
- Base: `python:3.11-slim`
- Run as non-root user (`extractor`, uid 1000)
- `CMD ["python", "main.py"]`

### Step 4 — Generate dbt Models (All 4 Layers)

Create the following files:

#### Layer 1: Staging Warehouse
```
02_dbt/models/1_staging_warehouses/stg_<source>__<entity>.sql
02_dbt/models/1_staging_warehouses/_stg_<source>__models.yml
```

Staging model pattern:
```sql
WITH source AS (
    SELECT *
    FROM {{ source('<source_name>', '<entity>') }}
),

renamed AS (
    SELECT
        -- Cast and rename columns
        CAST(id AS STRING) AS <entity>_id,
        CAST(created_at AS TIMESTAMP) AS created_at,
        -- ... map all relevant columns
        _extracted_at
    FROM source
)

SELECT * FROM renamed
```

#### Layer 2: Warehouse
```
02_dbt/models/2_warehouses/wh_<source>__<entity>.sql
02_dbt/models/2_warehouses/_wh_<source>__models.yml
```

Warehouse model pattern: deduplicate, add surrogate keys, type enforcement.

#### Layer 3: Staging Marts
```
02_dbt/models/3_staging_marts/stg_mart_<domain>__<entity>.sql
```

Only if the entity joins with other sources or requires pre-aggregation.

#### Layer 4: Marts
```
02_dbt/models/4_marts/fct_<entity>.sql   (facts)
02_dbt/models/4_marts/dim_<entity>.sql   (dimensions)
02_dbt/models/4_marts/_mart_<domain>__models.yml
```

### Step 5 — Add the Source Declaration

Update `02_dbt/models/sources.yml` to add the new source block:
```yaml
  - name: <source_name>
    description: "..."
    catalog: "{{ env_var('DATABRICKS_CATALOG', 'supercharged_analyst') }}"
    schema: raw
    tables:
      - name: <entity>
        description: "..."
        columns:
          - name: id
            tests: [not_null, unique]
```

### Step 6 — Validate

Run these commands via the shell tool:
```bash
dbt compile --profiles-dir 02_dbt --project-dir 02_dbt
dbt run --profiles-dir 02_dbt --project-dir 02_dbt -s stg_<source>__<entity>+
```

If compilation fails, read the error and fix the SQL.

### Step 7 — Generate Infrastructure

Create or update:
- `infra/terraform/terraform.tfvars` — add to the `sources` map
- Inform the user they need to run `terraform plan` then `terraform apply`
  to provision the Glue job, EventBridge schedule, and Lambda orchestrator

### Step 8 — Summary

Print a summary of everything created:
- Extraction script path
- dbt model paths
- Source declaration changes
- Terraform changes needed
- Next steps for the user
