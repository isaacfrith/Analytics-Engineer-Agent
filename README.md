# Supercharged Analyst — AWS + Databricks + LangChain

A modern data stack for small analytics teams, adapted from the GCP-native
[Supercharged Analyst](https://github.com/jimmyGit538/supercharged_analyst_open) template.

This version replaces every GCP primitive with its **AWS + Databricks equivalent** and
swaps Claude Code CLI for a local **LangChain ReAct agent**.

## What you get

- **Containerised extraction jobs** — one Docker image per data source, running as ECS Fargate tasks
- **dbt transformation pipeline** — 4-layer model architecture landing in Databricks Unity Catalog
- **AWS Step Functions orchestration** — per-source pipeline state machines triggered by EventBridge
- **Terraform-managed infrastructure** — all AWS + Databricks resources as code
- **GitHub Actions CI** — lints Python + SQL and pushes Docker images to ECR on every PR
- **LangChain ReAct agent** — AI-powered `/add-data-source` skill that scaffolds a full new pipeline
- **Agent Registry** — append-only Unity Catalog audit log of every agent and skill version

## Stack

| Layer | Technology |
|:---|:---|
| Orchestrator | Local LangChain ReAct Agent (LangGraph) |
| Compute / Lakehouse | Databricks on AWS (SQL Warehouses + Unity Catalog) |
| Transformation Engine | `dbt-databricks` (Local CLI) |
| Extraction Compute | AWS ECS Fargate (one task per source) |
| Pipeline Orchestration | AWS Step Functions |
| Scheduling | Amazon EventBridge Scheduler |
| Docker Registry | Amazon ECR |
| Secrets | AWS Secrets Manager |
| Raw Storage | Amazon S3 |
| Infrastructure | Terraform (AWS + Databricks providers) |
| CI/CD | GitHub Actions (AWS OIDC — no static keys) |

## Prerequisites

- Python 3.11+
- [Terraform](https://developer.hashicorp.com/terraform/install) >= 1.5
- [Docker Desktop](https://www.docker.com/products/docker-desktop/) running
- [AWS CLI](https://aws.amazon.com/cli/) configured (`aws configure`)
- A Databricks workspace on AWS (with Unity Catalog enabled)
- An Anthropic API key (or AWS Bedrock access)

## Quick Start

### 1. Clone and set up
```bash
git clone https://github.com/YOUR_ORG/YOUR_REPO.git
cd YOUR_REPO
bash scripts/setup.sh
```

### 2. Configure environment
```bash
cp .env.example .env
# Edit .env — fill in DATABRICKS_HOST, DATABRICKS_TOKEN, DATABRICKS_HTTP_PATH,
# AWS_REGION, S3_RAW_BUCKET, and ANTHROPIC_API_KEY
```

### 3. Verify Databricks connection
```bash
source .env
make dbt-debug
```

### 4. Provision AWS infrastructure
```bash
cd infra/terraform
cp terraform.tfvars.example terraform.tfvars
# Edit terraform.tfvars
make infra-init
make infra-plan   # review resources
make infra-apply
```

### 5. Start the agent
```bash
make agent
```

Then type a prompt like:
```
Add a new data source: Stripe payments API. Extract all charges daily (incremental by created timestamp).
```

## dbt Local Development

```bash
# Verify connection
make dbt-debug

# Compile SQL without running
make dbt-compile

# Run all models
make dbt-run

# Run a specific model
make dbt-run-model MODEL=stg_stripe__charges

# Run tests
make dbt-test

# Serve docs locally
make dbt-docs
```

Models write to the `dbt_dev` schema in the `supercharged_analyst` Unity Catalog when using
the `dev` target.

## Project Structure

```
01_extraction/          # One subdirectory per data source (main.py, Dockerfile, requirements.txt)
02_dbt/                 # dbt Core project
  models/
    1_staging_warehouses/   # Staging views from raw
    2_warehouses/           # Cleaned warehouse tables
    3_staging_marts/        # Staging views for mart layer
    4_marts/                # Fact and dimension tables
agent/                  # LangChain ReAct agent
  main.py               # Entrypoint — run this
  tools/                # Custom LangChain tools
  skills/               # Skill prompt files
infra/
  terraform/            # All AWS + Databricks infrastructure as code
  step_functions/       # Pipeline state machine definitions
  agent_registry/       # Unity Catalog audit log for agent versions
scripts/                # Utility shell scripts
docs/                   # Architecture and reference docs
.github/workflows/      # CI only — lint + Docker build/push to ECR
```

## Adding a New Data Source

Start the agent and use the `add_data_source` skill:

```
Add a new data source for <your source>. Here's the API documentation: <docs>
```

The agent will:
1. Research the API and determine auth method
2. Generate `01_extraction/<source>/main.py`, `Dockerfile`, `requirements.txt`
3. Generate all 4 layers of dbt models
4. Generate the Step Functions pipeline definition
5. Add the Terraform ECS task + EventBridge schedule
6. Register the new source in the agent registry

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) (coming soon).
