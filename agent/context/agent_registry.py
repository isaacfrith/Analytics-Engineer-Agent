"""
agent/context/agent_registry.py — Agent Registry loader (Unity Catalog).

Reads agent instructions (AGENT.md) and skill definitions (agent/skills/*.md),
computes content hashes, and provides methods to sync them to the Unity Catalog
`agent_registry.agent_snapshots` table. This creates an append-only audit log
of every change to agent behaviour over time.

This is the Python interface used by the agent at startup. The full CLI
(sync, diff, list) is in infra/agent_registry/manage.py.
"""

from __future__ import annotations

import hashlib
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)

REPO_ROOT = Path(__file__).parent.parent.parent.resolve()


def _hash_content(content: str) -> str:
    """Compute a SHA-256 hash of the content."""
    return hashlib.sha256(content.encode("utf-8")).hexdigest()[:16]


def load_agent_definitions() -> dict:
    """
    Load all agent context files and return a dictionary of definitions.

    Returns:
        {
            "agent_instructions": {
                "name": "AGENT.md",
                "path": "/path/to/AGENT.md",
                "content": "...",
                "content_hash": "abc123...",
            },
            "skills": {
                "add_data_source": {
                    "name": "add_data_source",
                    "path": "/path/to/agent/skills/add_data_source.md",
                    "content": "...",
                    "content_hash": "def456...",
                },
                ...
            }
        }
    """
    definitions: dict = {"agent_instructions": None, "skills": {}}

    # Load AGENT.md
    agent_md = REPO_ROOT / "AGENT.md"
    if agent_md.exists():
        content = agent_md.read_text()
        definitions["agent_instructions"] = {
            "name": "AGENT.md",
            "path": str(agent_md),
            "content": content,
            "content_hash": _hash_content(content),
        }

    # Load skills
    skills_dir = REPO_ROOT / "agent" / "skills"
    if skills_dir.exists():
        for skill_file in sorted(skills_dir.glob("*.md")):
            content = skill_file.read_text()
            skill_name = skill_file.stem
            definitions["skills"][skill_name] = {
                "name": skill_name,
                "path": str(skill_file),
                "content": content,
                "content_hash": _hash_content(content),
            }

    return definitions


def get_snapshot_records() -> list[dict]:
    """
    Build a list of records ready to insert into the agent_registry table.

    Each record contains:
      - snapshot_type: 'agent' or 'skill'
      - name: identifier
      - content_hash: SHA-256 prefix
      - content_preview: first 500 chars
      - snapshot_at: UTC ISO timestamp
    """
    definitions = load_agent_definitions()
    now = datetime.now(timezone.utc).isoformat()
    records = []

    # Agent instructions
    if definitions["agent_instructions"]:
        info = definitions["agent_instructions"]
        records.append({
            "snapshot_type": "agent",
            "name": info["name"],
            "content_hash": info["content_hash"],
            "content_preview": info["content"][:500],
            "snapshot_at": now,
        })

    # Skills
    for skill_name, info in definitions["skills"].items():
        records.append({
            "snapshot_type": "skill",
            "name": skill_name,
            "content_hash": info["content_hash"],
            "content_preview": info["content"][:500],
            "snapshot_at": now,
        })

    return records


def sync_to_databricks(
    host: str,
    token: str,
    http_path: str,
    catalog: str = "supercharged_analyst",
    schema: str = "agent_registry",
) -> int:
    """
    Sync current agent/skill definitions to the Unity Catalog registry.

    Only inserts rows if the content_hash has changed since the last snapshot.

    Args:
        host: Databricks workspace hostname
        token: PAT token
        http_path: SQL Warehouse HTTP path
        catalog: Unity Catalog name
        schema: Schema containing the agent_snapshots table

    Returns:
        Number of new rows inserted.
    """
    from databricks import sql as databricks_sql

    records = get_snapshot_records()
    if not records:
        logger.info("No agent definitions found to sync.")
        return 0

    conn = databricks_sql.connect(
        server_hostname=host.replace("https://", "").rstrip("/"),
        http_path=http_path,
        access_token=token,
    )
    cursor = conn.cursor()

    inserted = 0
    table = f"{catalog}.{schema}.agent_snapshots"

    for record in records:
        # Check if this exact hash already exists
        cursor.execute(
            f"SELECT COUNT(*) FROM {table} "
            f"WHERE name = '{record['name']}' "
            f"AND content_hash = '{record['content_hash']}'"
        )
        count = cursor.fetchone()[0]

        if count == 0:
            # New or changed — insert snapshot
            preview = record["content_preview"].replace("'", "''")
            cursor.execute(
                f"INSERT INTO {table} "
                f"(snapshot_type, name, content_hash, content_preview, snapshot_at) "
                f"VALUES ("
                f"'{record['snapshot_type']}', "
                f"'{record['name']}', "
                f"'{record['content_hash']}', "
                f"'{preview}', "
                f"'{record['snapshot_at']}')"
            )
            inserted += 1
            logger.info("Inserted snapshot: %s/%s", record["snapshot_type"], record["name"])
        else:
            logger.debug("Unchanged: %s/%s", record["snapshot_type"], record["name"])

    cursor.close()
    conn.close()

    logger.info("Sync complete: %d new snapshots inserted.", inserted)
    return inserted
