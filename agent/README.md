# LangChain Analytics Agent

## Quick Start

```bash
# From the repo root:

# 1. Install dependencies
pip install -r agent/requirements.txt

# 2. Ensure .env is configured (DATABRICKS_HOST, DATABRICKS_TOKEN, etc.)
source .env

# 3. Run the agent
python agent/main.py
# or
make agent
```

## Architecture

The agent is a **LangGraph ReAct** (Reason + Act) loop powered by **AWS Bedrock** (Claude).

```
User Input
    │
    ▼
┌──────────────────────────┐
│  LangGraph ReAct Agent   │
│  ┌────────────────────┐  │
│  │  Reason            │  │  ← LLM thinks about the task
│  │  (System: AGENT.md)│  │
│  └────────┬───────────┘  │
│           │              │
│  ┌────────▼───────────┐  │
│  │  Act               │  │  ← LLM calls a tool
│  │  (Tool execution)  │  │
│  └────────┬───────────┘  │
│           │              │
│  ┌────────▼───────────┐  │
│  │  Observe           │  │  ← Tool result returned
│  │  (Parse output)    │  │
│  └────────┬───────────┘  │
│           │              │
│           ▼              │
│  (loop until done)       │
└──────────────────────────┘
    │
    ▼
Final Response
```

## Tools

| Tool | File | Description |
|:---|:---|:---|
| `read_file`, `write_file`, etc. | `tools/file_tools.py` | Sandboxed file operations within repo |
| `shell` | `tools/shell_tool.py` | Restricted shell (dbt, git read-only) |
| `databricks_sql` | `tools/databricks_tool.py` | Execute read-only SQL on Databricks |
| `databricks_schema_discovery` | `tools/databricks_tool.py` | Introspect Unity Catalog |
| `dbt_manifest` | `tools/manifest_tool.py` | Query dbt lineage from manifest.json |

## Skills

Skills are markdown files in `agent/skills/` that provide step-by-step instructions
for complex workflows. Load them by typing `skill:<name>`:

```
skill:add_data_source     # Walk through adding a new data source
skill:run_dbt             # Safe dbt command patterns
```

## LLM Configuration

By default, the agent uses **AWS Bedrock** with Claude. Set `AGENT_LLM_PROVIDER` in `.env`:

| Provider | Env Var | Notes |
|:---|:---|:---|
| AWS Bedrock (default) | `AGENT_LLM_PROVIDER=bedrock` | Uses `~/.aws/credentials` |
| OpenAI / compatible | `AGENT_LLM_PROVIDER=openai` | Set `OPENAI_API_KEY` + optional `OPENAI_BASE_URL` |

## Security

- **File operations** are sandboxed to the repo root directory
- **Shell commands** are restricted to an allowlist (dbt, git read-only, etc.)
- **SQL queries** are read-only (INSERT/UPDATE/DELETE/DROP blocked)
- **Credentials** are never passed through the LLM — tools read env vars directly
