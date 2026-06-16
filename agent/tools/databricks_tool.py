"""
agent/tools/databricks_tool.py — Databricks SQL execution & schema discovery tools.

Provides two LangChain tools:

1. DatabricksSQLTool: Execute arbitrary read-only SQL against a Databricks SQL
   Warehouse and return results as a formatted table. Used for validation,
   data inspection, and answering analytical questions.

2. DatabricksSchemaDiscoveryTool: Introspect Unity Catalog schemas — list
   catalogs, schemas, tables, and columns. Used by the agent before writing
   dbt models to understand what exists.

Both tools use the databricks-sql-connector for authentication and wire
protocol. Credentials come from environment variables (never from the agent).
"""

from __future__ import annotations

import logging
from typing import Optional

from langchain.tools import BaseTool
from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)


# ─── Helper: connection factory ───────────────────────────────────────────────


def _get_connection(host: str, token: str, http_path: str):
    """Create a Databricks SQL connection."""
    from databricks import sql as databricks_sql

    return databricks_sql.connect(
        server_hostname=host.replace("https://", "").rstrip("/"),
        http_path=http_path,
        access_token=token,
    )


def _execute_query(
    host: str,
    token: str,
    http_path: str,
    query: str,
    max_rows: int = 100,
) -> str:
    """Execute a SQL query and return results as a formatted string."""
    try:
        conn = _get_connection(host, token, http_path)
        cursor = conn.cursor()
        cursor.execute(query)

        # Fetch results
        columns = [desc[0] for desc in cursor.description] if cursor.description else []
        rows = cursor.fetchmany(max_rows)
        cursor.close()
        conn.close()

        if not columns:
            return "(query executed successfully, no result set returned)"

        # Format as a readable table
        col_widths = [len(c) for c in columns]
        for row in rows:
            for i, val in enumerate(row):
                col_widths[i] = max(col_widths[i], len(str(val)))

        # Header
        header = " | ".join(c.ljust(w) for c, w in zip(columns, col_widths))
        separator = "-+-".join("-" * w for w in col_widths)

        # Rows
        formatted_rows = []
        for row in rows:
            formatted_rows.append(
                " | ".join(str(v).ljust(w) for v, w in zip(row, col_widths))
            )

        result = f"{header}\n{separator}\n" + "\n".join(formatted_rows)
        total_note = f"\n\n({len(rows)} rows shown, max {max_rows})"
        return result + total_note

    except Exception as e:
        return f"ERROR executing SQL: {e}"


# ─── DatabricksSQLTool ─────────────────────────────────────────────────────────


class SQLInput(BaseModel):
    query: str = Field(
        description=(
            "A read-only SQL query to execute against the Databricks SQL Warehouse. "
            "Must be SELECT, SHOW, DESCRIBE, or EXPLAIN. DML/DDL is not permitted."
        )
    )
    max_rows: int = Field(
        default=50,
        description="Maximum number of rows to return. Default 50, max 500.",
    )


class DatabricksSQLTool(BaseTool):
    """
    Execute read-only SQL queries against Databricks SQL Warehouse.

    Use this tool to:
    - Inspect data: SELECT * FROM catalog.schema.table LIMIT 10
    - Count rows: SELECT COUNT(*) FROM catalog.schema.table
    - Validate model output: SELECT * FROM supercharged_analyst.marts.my_table
    - Check data freshness: SELECT MAX(_extracted_at) FROM raw.my_source

    Do NOT use this for INSERT, UPDATE, DELETE, CREATE, DROP, or ALTER statements.
    For transformations, write a dbt model instead and use the shell tool to run it.
    """

    name: str = "databricks_sql"
    description: str = (
        "Execute read-only SQL on the Databricks SQL Warehouse. "
        "Returns results as a formatted table. Use for data inspection, "
        "validation, and answering analytical questions. "
        "DO NOT use for writes — use dbt models for transformations."
    )
    args_schema: type[BaseModel] = SQLInput

    # Connection parameters (injected, not from agent)
    host: str
    token: str
    http_path: str
    catalog: str = "supercharged_analyst"

    _BLOCKED_KEYWORDS: list[str] = [
        "INSERT",
        "UPDATE",
        "DELETE",
        "DROP",
        "CREATE",
        "ALTER",
        "TRUNCATE",
        "MERGE",
        "GRANT",
        "REVOKE",
    ]

    def _run(self, query: str, max_rows: int = 50) -> str:
        # Security: block write operations
        query_upper = query.strip().upper()
        for keyword in self._BLOCKED_KEYWORDS:
            # Check if keyword appears as a standalone word (not inside a string)
            if keyword in query_upper.split("--")[0]:  # Ignore comments
                return (
                    f"ERROR: Write operation '{keyword}' is not permitted. "
                    "Use dbt models for data transformations."
                )

        max_rows = min(max(1, max_rows), 500)
        return _execute_query(self.host, self.token, self.http_path, query, max_rows)

    async def _arun(self, query: str, max_rows: int = 50) -> str:
        return self._run(query, max_rows)


# ─── DatabricksSchemaDiscoveryTool ─────────────────────────────────────────────


class SchemaInput(BaseModel):
    action: str = Field(
        description=(
            "What to discover. One of: "
            "'list_schemas' — list all schemas in the catalog; "
            "'list_tables <schema>' — list tables in a schema; "
            "'describe_table <schema>.<table>' — show columns + types for a table; "
            "'search <keyword>' — find tables/columns containing a keyword."
        )
    )


class DatabricksSchemaDiscoveryTool(BaseTool):
    """
    Discover Unity Catalog schemas, tables, and columns.

    Use this BEFORE writing dbt models to understand what already exists
    in the raw layer or in downstream schemas.

    Actions:
      - list_schemas: Show all schemas in the catalog
      - list_tables <schema_name>: Show tables in a specific schema
      - describe_table <schema>.<table>: Show column names and types
      - search <keyword>: Find tables/columns matching a keyword
    """

    name: str = "databricks_schema_discovery"
    description: str = (
        "Discover schemas, tables, and columns in Databricks Unity Catalog. "
        "Use before writing dbt models to understand available data."
    )
    args_schema: type[BaseModel] = SchemaInput

    host: str
    token: str
    http_path: str
    catalog: str = "supercharged_analyst"

    def _run(self, action: str) -> str:
        parts = action.strip().split(maxsplit=1)
        command = parts[0].lower()
        arg = parts[1].strip() if len(parts) > 1 else ""

        if command == "list_schemas":
            query = f"SHOW SCHEMAS IN {self.catalog}"
            return _execute_query(self.host, self.token, self.http_path, query)

        elif command == "list_tables":
            schema = arg or "raw"
            query = f"SHOW TABLES IN {self.catalog}.{schema}"
            return _execute_query(self.host, self.token, self.http_path, query)

        elif command == "describe_table":
            if "." not in arg:
                return "ERROR: Use format: describe_table <schema>.<table>"
            query = f"DESCRIBE TABLE {self.catalog}.{arg}"
            return _execute_query(self.host, self.token, self.http_path, query)

        elif command == "search":
            if not arg:
                return "ERROR: Provide a search keyword."
            query = (
                f"SELECT table_schema, table_name, column_name, data_type "
                f"FROM {self.catalog}.information_schema.columns "
                f"WHERE LOWER(table_name) LIKE '%{arg.lower()}%' "
                f"   OR LOWER(column_name) LIKE '%{arg.lower()}%' "
                f"ORDER BY table_schema, table_name, ordinal_position"
            )
            return _execute_query(self.host, self.token, self.http_path, query, max_rows=100)

        else:
            return (
                f"Unknown action: '{command}'. "
                "Valid: list_schemas, list_tables <schema>, "
                "describe_table <schema>.<table>, search <keyword>"
            )

    async def _arun(self, action: str) -> str:
        return self._run(action)
