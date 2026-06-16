# Supercharged Analyst — Architecture Reference

## Overview

This document describes the full architecture of the AWS + Databricks + LangChain adaptation
of the Supercharged Analyst template.

## System Architecture

```
┌──────────────────────────────────────────────────────────────────────────────┐
│  Local Developer Machine                                                     │
│                                                                              │
│  ┌──────────────────────────────────────────────────────────────────────┐   │
│  │  LangChain ReAct Agent (agent/main.py)                               │   │
│  │                                                                      │   │
│  │  System Prompt: AGENT.md                                             │   │
│  │  Skills: agent/skills/*.md (loaded on demand)                        │   │
│  │                                                                      │   │
│  │  Tools:                                                              │   │
│  │  ┌─────────────┐ ┌──────────────┐ ┌─────────────────────────────┐  │   │
│  │  │ FileTools   │ │  ShellTool   │ │  DatabricksSQLTool          │  │   │
│  │  │ (sandboxed) │ │  (dbt CLI)   │ │  (schema discovery + query) │  │   │
│  │  └─────────────┘ └──────────────┘ └─────────────────────────────┘  │   │
│  │  ┌─────────────────────────────────────────────────────────────┐   │   │
│  │  │ ManifestTool (parses dbt manifest.json for lineage)         │   │   │
│  │  └─────────────────────────────────────────────────────────────┘   │   │
│  └──────────────────────────────────────────────────────────────────────┘   │
│                                                                              │
│  02_dbt/ (dbt-databricks project, 4-layer architecture)                     │
│  01_extraction/ (one subdir per source)                                      │
│  infra/terraform/ (AWS + Databricks providers)                               │
└──────────────────────────────────────────────────────────────────────────────┘
           │                                    │
           │ dbt run (via ShellTool)             │ Terraform apply
           ▼                                    ▼
┌──────────────────────────┐   ┌──────────────────────────────────────────────┐
│  Databricks on AWS       │   │  AWS                                         │
│                          │   │                                              │
│  Unity Catalog           │   │  ECR ← GitHub Actions CI                    │
│  ┌────────────────────┐  │   │   │                                          │
│  │ supercharged_analyst│  │   │   ▼                                          │
│  │ (catalog)          │  │   │  ECS Fargate Tasks (one per source)          │
│  │                    │  │   │   │                                          │
│  │  raw               │  │   │   │ writes Parquet                           │
│  │  staging_warehouses│  │   │   ▼                                          │
│  │  warehouses        │  │   │  S3 Raw Bucket                               │
│  │  staging_marts     │  │   │   │                                          │
│  │  marts             │  │   │   │ auto-discovered                          │
│  │  agent_registry    │  │◄──┘   │                                          │
│  └────────────────────┘  │       │ Databricks Auto Loader                   │
│                          │◄──────┘                                          │
│  SQL Warehouse           │   │  Step Functions (pipeline orchestration)     │
│  (serverless or pro)     │   │  EventBridge Scheduler (cron triggers)       │
│                          │   │  Secrets Manager (API keys, Databricks PAT)  │
└──────────────────────────┘   └──────────────────────────────────────────────┘
```

## Data Flow

### Extraction → Raw
1. **EventBridge Scheduler** fires a cron rule (configurable per source)
2. **Step Functions** starts a pipeline execution for the source
3. **ECS Fargate** runs the Docker container for the source (`01_extraction/<source>/main.py`)
4. The extraction script fetches data from the source API and writes **Parquet** files to **S3**
5. **Databricks Auto Loader** (or `COPY INTO`) detects new files and loads them into the `raw` Unity Catalog schema

### Transformation (dbt)
6. **Step Functions** moves to the next state: trigger dbt run (via ECS Fargate dbt runner)
7. `dbt run` compiles Jinja-templated SQL and executes it against the **Databricks SQL Warehouse**
8. Models execute in dependency order: `raw → staging_warehouses → warehouses → staging_marts → marts`
9. `dbt test` runs schema and data quality tests
10. Results are available in the `supercharged_analyst` Unity Catalog

### Agent-Driven Development (Local)
- Developer runs `make agent` to start the LangChain agent
- Agent receives a natural-language request (e.g. "add Stripe as a data source")
- Agent uses `FileTools` to scaffold new extraction script, dbt models, infra config
- Agent uses `ShellTool` to run `dbt compile` / `dbt run` / `dbt test`
- Agent uses `DatabricksSQLTool` to inspect schemas and validate outputs
- Agent uses `ManifestTool` to understand lineage before creating new models

## Unity Catalog Structure

```
supercharged_analyst (catalog)
├── raw                    # Raw tables from S3 (external tables, unmodified)
├── staging_warehouses     # dbt layer 1: light-touch staging views
├── warehouses             # dbt layer 2: cleaned, typed, deduplicated tables
├── staging_marts          # dbt layer 3: business-logic joins
├── marts                  # dbt layer 4: analytics-ready facts & dimensions
├── dbt_dev                # Dev isolation schema (all dev runs land here)
└── agent_registry         # Append-only audit log for agent/skill versions
```

## Security Model

- **No static AWS keys**: GitHub Actions uses OIDC federation; local dev uses `~/.aws/credentials` profiles
- **No secrets in code**: All credentials injected via env vars or AWS Secrets Manager
- **LLM never sees raw data**: The agent works with schemas, model definitions, and aggregated query results only
- **Sandboxed file operations**: `FileManagementToolkit` is restricted to the repo root directory
- **Allowlisted shell commands**: `ShellTool` only permits `dbt`, `git`, and `terraform` commands

## Key Design Decisions

### Why LangGraph instead of `initialize_agent`?
LangGraph provides a stateful graph-based ReAct loop with full control over the agent's
reasoning steps, tool call history, and checkpointing. This is important for long-running
tasks like "add a new data source" that involve many tool calls.

### Why ECS Fargate for extraction?
Cloud Run Jobs and ECS Fargate are functionally equivalent — both run containerised,
short-lived tasks on demand. ECS Fargate is the natural AWS equivalent, integrating
natively with ECR, Secrets Manager, IAM task roles, and CloudWatch Logs.

### Why Step Functions instead of Airflow?
Step Functions has no persistent infrastructure to manage (unlike MWAA), integrates
natively with ECS, and each state machine is defined as a single JSON file (equivalent
to the original Cloud Workflow YAML). For simple sequential pipelines this is ideal.

### Why Unity Catalog for the agent registry?
The original used BigQuery as the audit log for agent/skill versions. Unity Catalog is the
natural Databricks equivalent — it's already provisioned for dbt models and supports
fine-grained access control. Using it for the registry avoids an additional dependency.
