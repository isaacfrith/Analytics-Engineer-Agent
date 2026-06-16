.PHONY: help setup agent dbt-debug dbt-compile dbt-run dbt-test dbt-docs infra-init infra-plan infra-apply lint

# ─── Config ───────────────────────────────────────────────────────────────────
DBT_FLAGS := --profiles-dir 02_dbt --project-dir 02_dbt
AGENT_DIR := agent

help: ## Show this help
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "\033[36m%-20s\033[0m %s\n", $$1, $$2}'

# ─── Setup ────────────────────────────────────────────────────────────────────
setup: ## Install all dependencies and pre-commit hooks
	@bash scripts/setup.sh

# ─── Agent ────────────────────────────────────────────────────────────────────
agent: ## Start the LangChain analytics agent
	@echo "Starting Supercharged Analyst agent..."
	@cd $(AGENT_DIR) && python main.py

# ─── dbt ──────────────────────────────────────────────────────────────────────
dbt-debug: ## Verify Databricks connection
	dbt debug $(DBT_FLAGS)

dbt-deps: ## Install dbt packages
	dbt deps $(DBT_FLAGS)

dbt-compile: ## Compile SQL without executing
	dbt compile $(DBT_FLAGS)

dbt-run: ## Run all dbt models
	dbt run $(DBT_FLAGS)

dbt-run-model: ## Run a single model: make dbt-run-model MODEL=stg_example__table
	dbt run -s $(MODEL) $(DBT_FLAGS)

dbt-test: ## Run dbt tests
	dbt test $(DBT_FLAGS)

dbt-docs: ## Generate and serve dbt docs
	dbt docs generate $(DBT_FLAGS)
	dbt docs serve $(DBT_FLAGS)

dbt-build: ## Run + test all models
	dbt build $(DBT_FLAGS)

# ─── Agent Registry ───────────────────────────────────────────────────────────
registry-sync: ## Sync agent/skill definitions to Unity Catalog
	python infra/agent_registry/manage.py sync

registry-list: ## List registered agents and skills
	python infra/agent_registry/manage.py list

registry-diff: ## Show changes since last snapshot
	python infra/agent_registry/manage.py diff

# ─── Infra ────────────────────────────────────────────────────────────────────
infra-init: ## Initialise Terraform
	cd infra/terraform && terraform init

infra-plan: ## Show Terraform plan
	cd infra/terraform && terraform plan

infra-apply: ## Apply Terraform changes (will prompt for confirmation)
	cd infra/terraform && terraform apply

infra-destroy: ## Destroy all infrastructure (DANGEROUS)
	cd infra/terraform && terraform destroy

# ─── Lint ─────────────────────────────────────────────────────────────────────
lint: ## Run all linters
	ruff check . --fix
	ruff format .
	sqlfluff lint 02_dbt/models/ --dialect sparksql

lint-sql: ## Lint SQL only
	sqlfluff lint 02_dbt/models/ --dialect sparksql

lint-fix: ## Auto-fix SQL lint issues
	sqlfluff fix 02_dbt/models/ --dialect sparksql
