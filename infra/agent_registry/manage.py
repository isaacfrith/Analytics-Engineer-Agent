"""
infra/agent_registry/manage.py — Agent Registry CLI.

Commands:
    sync    Snapshot current agent/skill definitions to Unity Catalog
    diff    Show changes since the last snapshot
    list    List all registered snapshots

Usage:
    python infra/agent_registry/manage.py sync
    python infra/agent_registry/manage.py diff
    python infra/agent_registry/manage.py list
"""

import os
import sys
from pathlib import Path

# Add repo root to path so we can import from agent/
REPO_ROOT = Path(__file__).parent.parent.parent.resolve()
sys.path.insert(0, str(REPO_ROOT / "agent"))

from dotenv import load_dotenv

load_dotenv(REPO_ROOT / ".env")

from context.agent_registry import (
    get_snapshot_records,
    load_agent_definitions,
    sync_to_databricks,
)


def cmd_sync():
    """Sync current definitions to Unity Catalog."""
    host = os.environ.get("DATABRICKS_HOST")
    token = os.environ.get("DATABRICKS_TOKEN")
    http_path = os.environ.get("DATABRICKS_HTTP_PATH")
    catalog = os.environ.get("DATABRICKS_CATALOG", "supercharged_analyst")

    if not all([host, token, http_path]):
        print("ERROR: Set DATABRICKS_HOST, DATABRICKS_TOKEN, DATABRICKS_HTTP_PATH in .env")
        sys.exit(1)

    count = sync_to_databricks(
        host=host,
        token=token,
        http_path=http_path,
        catalog=catalog,
    )
    print(f"Sync complete: {count} new snapshot(s) inserted.")


def cmd_diff():
    """Show current definitions and their hashes (compare visually with last sync)."""
    definitions = load_agent_definitions()

    print("Current Agent Definitions")
    print("=" * 60)

    if definitions["agent_instructions"]:
        info = definitions["agent_instructions"]
        print(f"\n[agent] {info['name']}")
        print(f"  Hash: {info['content_hash']}")
        print(f"  Path: {info['path']}")
        print(f"  Size: {len(info['content'])} chars")

    for skill_name, info in definitions["skills"].items():
        print(f"\n[skill] {skill_name}")
        print(f"  Hash: {info['content_hash']}")
        print(f"  Path: {info['path']}")
        print(f"  Size: {len(info['content'])} chars")


def cmd_list():
    """List all snapshot records that would be synced."""
    records = get_snapshot_records()
    if not records:
        print("No agent definitions found.")
        return

    print(f"{'Type':<10} {'Name':<25} {'Hash':<18} {'Timestamp'}")
    print("-" * 75)
    for r in records:
        print(f"{r['snapshot_type']:<10} {r['name']:<25} {r['content_hash']:<18} {r['snapshot_at']}")


def main():
    if len(sys.argv) < 2:
        print("Usage: python manage.py <sync|diff|list>")
        sys.exit(1)

    command = sys.argv[1].lower()
    commands = {
        "sync": cmd_sync,
        "diff": cmd_diff,
        "list": cmd_list,
    }

    if command not in commands:
        print(f"Unknown command: {command}")
        print(f"Available: {', '.join(commands.keys())}")
        sys.exit(1)

    commands[command]()


if __name__ == "__main__":
    main()
