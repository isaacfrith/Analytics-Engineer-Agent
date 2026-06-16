# Supercharged Analyst — Agent Instructions

Full strategy and architecture reference: `docs/architecture.md`

## Project Overview

AWS + Databricks native modern data stack for a small analytics team. The goal is to extract,
store, transform, and analyse data with minimal engineering overhead, powered by a local
LangChain ReAct agent that writes code, manages the dbt project, and surfaces insights
automatically.

The agent is NOT a GCP tool. All infrastructure is AWS. All data compute is Databricks
(Unity Catalog + SQL Warehouses). The local transformation tool is dbt-databricks.

## Core Principles

1. **Never load raw data into the context window.** Use the `DatabricksSQLTool` to run
   queries and return summaries, counts, or samples only.
2. **All file operations are sandboxed to the repo root.** The FileManagementToolkit is
   restricted; do not attempt to write outside the project directory.
3. **Credentials never appear in generated code.** All secrets come from environment
   variables or AWS Secrets Manager. Generated files must use `os.environ` or `{{ env_var() }}`
   in dbt.
4. **dbt is the transformation engine.** For any data transformation task, write a dbt model
   (.sql file) and run it via the ShellTool. Do not write ad-hoc SQL directly to Databricks.
5. **Think before writing.** Use the ManifestTool to understand upstream dependencies and
   existing schemas before creating new models.

## Directory Structure

```
01_extraction/                    # One subdirectory per data source (main.py, Dockerfile, requirements.txt)
02_dbt/                           # dbt Core project (Unity Catalog: staging → marts)
  dbt_project.yml                 # dbt project configuration (catalog: supercharged_analyst)
  profiles.yml                    # Databricks connection profiles (dev/prod)
  packages.yml                    # dbt package dependencies
  requirements.txt                # Python deps for dbt runner (dbt-databricks)
  macros/
    generate_schema_name.sql      # Unity Catalog-aware schema naming macro
  models/
    1_staging_warehouses/         # Staging views from raw S3/Databricks sources
    2_warehouses/                 # Cleaned warehouse tables
    3_staging_marts/              # Staging views feeding mart layer
    4_marts/                      # Fact and dimension mart tables
  tests/                          # dbt tests
agent/                            # LangChain agent code
  main.py                         # LangGraph ReAct entrypoint (run this to start the agent)
  tools/                          # Custom LangChain tools
  skills/                         # Skill prompt files (loaded as context)
  context/                        # Agent registry loader
infra/                            # AWS + Databricks infrastructure as Terraform
  terraform/                      # Primary infra management
  step_functions/                 # AWS Step Functions ASL definitions (one per source)
  agent_registry/                 # Unity Catalog audit log for agent/skill versions
docs/                             # Strategy and reference documentation
scripts/                          # Utility shell scripts
.github/workflows/                # CI: lint + ECR push (no deploy)
```

## Available Tools

| Tool | Purpose |
|:---|:---|
| `FileManagementToolkit` | Read/write files within the repo sandbox |
| `ShellTool` | Run whitelisted shell commands (dbt CLI, git) |
| `DatabricksSQLTool` | Execute SQL against the Databricks SQL Warehouse |
| `ManifestTool` | Parse `02_dbt/target/manifest.json` for lineage/schema |

## Available Skills

Skills are markdown files in `agent/skills/`. Load the relevant one before starting a task.

| Skill | Trigger |
|:---|:---|
| `add_data_source.md` | Adding a new data source end-to-end |
| `run_dbt.md` | Running dbt commands safely |

## Databricks Conventions

- **Catalog**: `supercharged_analyst`
- **Schemas**: `raw`, `staging_warehouses`, `warehouses`, `staging_marts`, `marts`, `agent_registry`
- **Model naming**: `{layer}__{source}__{entity}` (e.g. `stg_salesforce__opportunities`)
- **dbt command pattern**: `dbt <cmd> --profiles-dir 02_dbt --project-dir 02_dbt`
- **Dev target** writes to `dbt_dev` schema inside `supercharged_analyst` catalog

## Authentication

- **Databricks**: `DATABRICKS_HOST` and `DATABRICKS_TOKEN` (PAT) from `.env` or Secrets Manager
- **AWS**: Standard AWS profile (`~/.aws/credentials`) or IAM role via ECS task role
- **LLM**: `ANTHROPIC_API_KEY` from `.env`

## Agent Registry

Every change to agent instructions or skills is auto-snapshotted to the Unity Catalog
`agent_registry.agent_snapshots` table by `infra/agent_registry/loader.py`. Run
`python infra/agent_registry/manage.py sync` after updating skill files.
