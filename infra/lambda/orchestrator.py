"""
infra/lambda/orchestrator.py — Pipeline orchestration Lambda.

Triggered by EventBridge, this Lambda function:
  1. Starts an AWS Glue extraction job for the specified source
  2. Optionally triggers a dbt run via the Databricks Jobs API

Input event (from EventBridge):
  {
    "source_name": "stripe",
    "glue_job": "supercharged-analyst-dev-extract-stripe",
    "action": "extract_and_transform"
  }

Actions:
  - "extract_only": Start Glue job only
  - "extract_and_transform": Start Glue job, then trigger dbt run
  - "transform_only": Trigger dbt run only
"""

import json
import logging
import os
import urllib.request
import urllib.error

import boto3

logger = logging.getLogger()
logger.setLevel(logging.INFO)

# ─── Clients ──────────────────────────────────────────────────────────────────
glue_client = boto3.client("glue")
secrets_client = boto3.client("secretsmanager")

# ─── Config ───────────────────────────────────────────────────────────────────
DATABRICKS_HOST = os.environ.get("DATABRICKS_HOST", "")
ENVIRONMENT = os.environ.get("ENVIRONMENT", "dev")


def get_databricks_token() -> str:
    """Retrieve Databricks PAT from Secrets Manager."""
    try:
        response = secrets_client.get_secret_value(
            SecretId=f"{os.environ.get('PROJECT_NAME', 'supercharged-analyst')}-databricks-pat"
        )
        secret = json.loads(response["SecretString"])
        return secret.get("token", "")
    except Exception as e:
        logger.error("Failed to retrieve Databricks token: %s", e)
        return ""


def start_glue_job(job_name: str, source_name: str) -> str:
    """Start an AWS Glue job and return the run ID."""
    response = glue_client.start_job_run(
        JobName=job_name,
        Arguments={
            "--SOURCE_NAME": source_name,
        },
    )
    run_id = response["JobRunId"]
    logger.info("Started Glue job '%s', run ID: %s", job_name, run_id)
    return run_id


def trigger_dbt_run(source_name: str) -> dict:
    """
    Trigger a dbt run via the Databricks Jobs API.

    This assumes a Databricks Job has been pre-configured to run
    dbt commands. If no job exists, this function will log a warning
    and return gracefully.
    """
    token = get_databricks_token()
    if not token:
        logger.warning("No Databricks token available. Skipping dbt trigger.")
        return {"status": "skipped", "reason": "no_token"}

    if not DATABRICKS_HOST:
        logger.warning("DATABRICKS_HOST not set. Skipping dbt trigger.")
        return {"status": "skipped", "reason": "no_host"}

    # Use the Databricks Jobs API to submit a one-time run
    host = DATABRICKS_HOST.rstrip("/")
    url = f"{host}/api/2.1/jobs/runs/submit"

    payload = json.dumps({
        "run_name": f"dbt-run-{source_name}-{ENVIRONMENT}",
        "tasks": [
            {
                "task_key": "dbt_run",
                "description": f"dbt run for {source_name}",
                "sql_task": {
                    "query": {
                        # This is a placeholder. In practice, configure a proper
                        # Databricks Job with a dbt task or use the dbt Cloud API.
                        "query_id": "placeholder"
                    },
                    "warehouse_id": os.environ.get("DATABRICKS_WAREHOUSE_ID", ""),
                },
            }
        ],
    }).encode("utf-8")

    req = urllib.request.Request(
        url,
        data=payload,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        },
    )

    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            result = json.loads(resp.read().decode())
            logger.info("Databricks run submitted: %s", result)
            return {"status": "submitted", "run_id": result.get("run_id")}
    except urllib.error.HTTPError as e:
        error_body = e.read().decode() if e.fp else str(e)
        logger.error("Databricks API error: %s — %s", e.code, error_body)
        return {"status": "error", "code": e.code, "message": error_body}


# ─── Handler ──────────────────────────────────────────────────────────────────


def handler(event, context):
    """Lambda handler — triggered by EventBridge."""
    logger.info("Received event: %s", json.dumps(event))

    source_name = event.get("source_name", "unknown")
    glue_job = event.get("glue_job", "")
    action = event.get("action", "extract_and_transform")

    result = {
        "source_name": source_name,
        "action": action,
        "glue": None,
        "dbt": None,
    }

    # Step 1: Extraction (Glue)
    if action in ("extract_only", "extract_and_transform"):
        if not glue_job:
            logger.error("No glue_job specified in event.")
            result["glue"] = {"status": "error", "message": "no glue_job in event"}
        else:
            try:
                run_id = start_glue_job(glue_job, source_name)
                result["glue"] = {"status": "started", "run_id": run_id}
            except Exception as e:
                logger.error("Failed to start Glue job: %s", e)
                result["glue"] = {"status": "error", "message": str(e)}

    # Step 2: Transformation (dbt via Databricks)
    if action in ("transform_only", "extract_and_transform"):
        result["dbt"] = trigger_dbt_run(source_name)

    logger.info("Result: %s", json.dumps(result))
    return result
