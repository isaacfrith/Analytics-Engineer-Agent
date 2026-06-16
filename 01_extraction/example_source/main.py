"""
example_source/main.py — Example extraction job.

This script is the template for all extraction jobs in the pipeline.
Each data source gets its own copy in 01_extraction/<source_name>/main.py.

Pattern:
  1. Fetch data from the source API / database
  2. Convert to Parquet (columnar, efficient for Databricks ingestion)
  3. Upload to S3 raw landing zone
  4. Databricks picks up the file via Auto Loader or COPY INTO

The LangChain agent (agent/skills/add_data_source.md) will generate a
customised version of this file for each new source.

Environment variables required:
  - S3_RAW_BUCKET: Target S3 bucket name
  - AWS_REGION: AWS region for S3 client
  - SOURCE_API_KEY: API key for the source (loaded from Secrets Manager in ECS)
"""

import json
import logging
import os
from datetime import datetime, timezone

import boto3
import pandas as pd
import requests

# ─── Config ───────────────────────────────────────────────────────────────────
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)

SOURCE_NAME = "example_source"
S3_BUCKET = os.environ["S3_RAW_BUCKET"]
AWS_REGION = os.environ.get("AWS_REGION", "us-east-1")
API_KEY = os.environ.get("SOURCE_API_KEY", "")  # Injected from Secrets Manager in ECS

# ─── Extraction ───────────────────────────────────────────────────────────────


def fetch_data() -> list[dict]:
    """
    Fetch data from the source.
    Replace this with real API call, database query, etc.
    """
    logger.info("Fetching data from %s...", SOURCE_NAME)

    # Example: HTTP API call
    # response = requests.get(
    #     "https://api.example.com/v1/records",
    #     headers={"Authorization": f"Bearer {API_KEY}"},
    #     timeout=30,
    # )
    # response.raise_for_status()
    # return response.json()["records"]

    # Placeholder data for the example
    return [
        {
            "id": "1",
            "name": "Example Record",
            "value": 42.0,
            "created_at": "2024-01-01T00:00:00Z",
        }
    ]


def transform(records: list[dict]) -> pd.DataFrame:
    """Light-touch transformation: add extraction metadata, ensure consistent types."""
    df = pd.DataFrame(records)
    df["_extracted_at"] = datetime.now(timezone.utc).isoformat()
    df["_source"] = SOURCE_NAME
    return df


def upload_to_s3(df: pd.DataFrame, s3_client) -> str:
    """Upload DataFrame as Parquet to S3 raw landing zone."""
    timestamp = datetime.now(timezone.utc).strftime("%Y/%m/%d/%H%M%S")
    s3_key = f"raw/{SOURCE_NAME}/{timestamp}.parquet"

    # Write Parquet to in-memory buffer and upload
    import io
    buffer = io.BytesIO()
    df.to_parquet(buffer, index=False, engine="pyarrow")
    buffer.seek(0)

    s3_client.put_object(
        Bucket=S3_BUCKET,
        Key=s3_key,
        Body=buffer.getvalue(),
        ContentType="application/octet-stream",
    )
    s3_path = f"s3://{S3_BUCKET}/{s3_key}"
    logger.info("Uploaded %d rows to %s", len(df), s3_path)
    return s3_path


# ─── Entrypoint ───────────────────────────────────────────────────────────────


def main():
    logger.info("Starting extraction for source: %s", SOURCE_NAME)

    s3_client = boto3.client("s3", region_name=AWS_REGION)

    records = fetch_data()
    if not records:
        logger.warning("No records returned from source. Exiting.")
        return

    df = transform(records)
    s3_path = upload_to_s3(df, s3_client)

    logger.info("Extraction complete. %d rows written to %s", len(df), s3_path)


if __name__ == "__main__":
    main()
