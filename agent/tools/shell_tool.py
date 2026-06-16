"""
agent/tools/shell_tool.py — Restricted shell execution tool.

Wraps a subprocess-based tool that allows the agent to run shell commands,
but ONLY from an allowlist of safe command prefixes. This prevents the agent
from running arbitrary system commands.

Allowed commands:
  - dbt <args>        — run dbt commands against Databricks
  - git status / git log / git diff  — read-only git operations
  - terraform fmt     — format Terraform files (read-only formatting)
  - python -c         — inline Python (for quick computations only)

Explicitly BLOCKED:
  - rm, sudo, curl, wget, pip install, aws (direct), etc.
"""

import subprocess
from typing import Optional

from langchain.tools import BaseTool
from pydantic import BaseModel, Field


# ─── Allowlist ────────────────────────────────────────────────────────────────

ALLOWED_PREFIXES = [
    "dbt ",
    "dbt\t",
    "git status",
    "git log",
    "git diff",
    "git show",
    "git branch",
    "terraform fmt",
    "terraform validate",
    "sqlfluff lint",
    "sqlfluff fix",
    "python -c",
]

BLOCKED_KEYWORDS = [
    "rm ",
    "sudo",
    "curl",
    "wget",
    "pip install",
    "pip uninstall",
    "chmod",
    "chown",
    "shutdown",
    "reboot",
    "mkfs",
    "> /dev",
    "dd if",
]


def is_allowed(command: str) -> bool:
    """Return True if the command is permitted."""
    cmd = command.strip().lower()

    # Check blocked keywords first (security)
    for blocked in BLOCKED_KEYWORDS:
        if blocked in cmd:
            return False

    # Check allowlist
    for prefix in ALLOWED_PREFIXES:
        if cmd.startswith(prefix.lower()):
            return True

    return False


# ─── Tool Input Schema ────────────────────────────────────────────────────────


class ShellInput(BaseModel):
    command: str = Field(description="Shell command to execute. Must be in the allowlist.")


# ─── Tool ─────────────────────────────────────────────────────────────────────


class RestrictedShellTool(BaseTool):
    """
    Executes whitelisted shell commands in the repo working directory.
    Use this to run dbt commands, check git status, or format Terraform.

    Examples:
        dbt debug --profiles-dir 02_dbt --project-dir 02_dbt
        dbt run --profiles-dir 02_dbt --project-dir 02_dbt -s stg_example__table
        dbt test --profiles-dir 02_dbt --project-dir 02_dbt
        dbt compile --profiles-dir 02_dbt --project-dir 02_dbt
        git diff HEAD~1 HEAD -- 02_dbt/
    """

    name: str = "shell"
    description: str = (
        "Runs whitelisted shell commands (dbt, git read-only, terraform fmt). "
        "Use for dbt operations: dbt run, dbt test, dbt compile, dbt debug. "
        "Always use: --profiles-dir 02_dbt --project-dir 02_dbt with dbt commands."
    )
    args_schema: type[BaseModel] = ShellInput
    cwd: str = "."
    timeout: int = 300  # 5 minutes max per command

    def _run(self, command: str) -> str:
        if not is_allowed(command):
            return (
                f"ERROR: Command not in allowlist: '{command}'\n"
                f"Allowed prefixes: {ALLOWED_PREFIXES}\n"
                "Please use only dbt, git (read-only), terraform fmt, or sqlfluff commands."
            )

        try:
            result = subprocess.run(
                command,
                shell=True,
                cwd=self.cwd,
                capture_output=True,
                text=True,
                timeout=self.timeout,
            )
            output = ""
            if result.stdout:
                output += result.stdout
            if result.stderr:
                output += f"\nSTDERR:\n{result.stderr}"
            if result.returncode != 0:
                output += f"\n[Exit code: {result.returncode}]"
            return output or "(no output)"
        except subprocess.TimeoutExpired:
            return f"ERROR: Command timed out after {self.timeout}s: {command}"
        except Exception as e:
            return f"ERROR running command: {e}"

    async def _arun(self, command: str) -> str:
        return self._run(command)


def get_shell_tool(cwd: str = ".") -> RestrictedShellTool:
    """Return a configured RestrictedShellTool for the given working directory."""
    return RestrictedShellTool(cwd=cwd)
