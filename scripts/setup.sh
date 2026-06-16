#!/usr/bin/env bash
# scripts/setup.sh — One-time local setup for the Supercharged Analyst (AWS + Databricks stack)
set -euo pipefail

GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m'

echo -e "${GREEN}=== Supercharged Analyst — Local Setup ===${NC}"

# ─── Python version check ──────────────────────────────────────────────────────
REQUIRED_PYTHON="3.11"
PYTHON_VERSION=$(python3 --version 2>&1 | awk '{print $2}')
echo "Python version: $PYTHON_VERSION"
if [[ "$(echo "$PYTHON_VERSION" | cut -d. -f1-2)" < "$REQUIRED_PYTHON" ]]; then
  echo -e "${RED}ERROR: Python >= $REQUIRED_PYTHON is required. Found: $PYTHON_VERSION${NC}"
  exit 1
fi

# ─── .env setup ───────────────────────────────────────────────────────────────
if [ ! -f .env ]; then
  echo -e "${YELLOW}Creating .env from .env.example — fill in your values before running the agent.${NC}"
  cp .env.example .env
else
  echo ".env already exists, skipping."
fi

# ─── Virtual environment ──────────────────────────────────────────────────────
if [ ! -d .venv ]; then
  echo "Creating virtual environment..."
  python3 -m venv .venv
fi
source .venv/bin/activate

# ─── Agent dependencies ───────────────────────────────────────────────────────
echo "Installing agent dependencies..."
pip install -q --upgrade pip
pip install -q -r agent/requirements.txt

# ─── dbt dependencies ─────────────────────────────────────────────────────────
echo "Installing dbt-databricks..."
pip install -q -r 02_dbt/requirements.txt

# ─── dbt packages ─────────────────────────────────────────────────────────────
echo "Installing dbt packages..."
dbt deps --profiles-dir 02_dbt --project-dir 02_dbt || \
  echo -e "${YELLOW}WARNING: dbt deps failed — set DATABRICKS_HOST/TOKEN in .env first.${NC}"

# ─── Agent registry dependencies ──────────────────────────────────────────────
if [ -f infra/agent_registry/requirements.txt ]; then
  echo "Installing agent registry dependencies..."
  pip install -q -r infra/agent_registry/requirements.txt
fi

# ─── Pre-commit ───────────────────────────────────────────────────────────────
echo "Installing and setting up pre-commit hooks..."
pip install -q pre-commit
pre-commit install

# ─── Tool checks ──────────────────────────────────────────────────────────────
echo ""
echo "Checking required tools..."

check_tool() {
  if command -v "$1" &>/dev/null; then
    echo -e "  ${GREEN}✓${NC} $1"
  else
    echo -e "  ${RED}✗ $1 not found — install it before proceeding${NC}"
  fi
}

check_tool terraform
check_tool aws
check_tool docker
check_tool dbt

# ─── Validate env vars (non-blocking) ────────────────────────────────────────
echo ""
echo "Checking environment variables (from .env)..."
source .env 2>/dev/null || true

check_env_var() {
  if [ -n "${!1:-}" ]; then
    echo -e "  ${GREEN}✓${NC} $1"
  else
    echo -e "  ${YELLOW}?${NC} $1 not set — update .env"
  fi
}

check_env_var ANTHROPIC_API_KEY
check_env_var DATABRICKS_HOST
check_env_var DATABRICKS_TOKEN
check_env_var DATABRICKS_HTTP_PATH
check_env_var AWS_REGION
check_env_var S3_RAW_BUCKET

echo ""
echo -e "${GREEN}Setup complete!${NC}"
echo ""
echo "Next steps:"
echo "  1. Edit .env with your Databricks + AWS credentials"
echo "  2. Run: make dbt-debug   # verify Databricks connection"
echo "  3. Run: make agent       # start the LangChain agent"
echo ""
