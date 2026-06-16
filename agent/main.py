"""
agent/main.py — Supercharged Analyst LangGraph ReAct Agent

Entry point for the analytics engineering agent. Uses LangGraph to implement
a stateful ReAct (Reason + Act) loop powered by AWS Bedrock (Claude).

Usage:
    python agent/main.py
    # or
    make agent

The agent reads AGENT.md as its system context and loads skills from
agent/skills/ on demand. It can read/write files, run dbt commands,
execute SQL against Databricks, and query dbt lineage from the manifest.
"""

import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from langchain_core.messages import HumanMessage, SystemMessage
from langgraph.prebuilt import create_react_agent
from rich.console import Console
from rich.panel import Panel
from rich.prompt import Prompt

# Load environment variables from .env (if present)
load_dotenv(Path(__file__).parent.parent / ".env")

# Import our custom tools
from tools.databricks_tool import DatabricksSQLTool, DatabricksSchemaDiscoveryTool
from tools.file_tools import get_file_tools
from tools.manifest_tool import ManifestTool
from tools.shell_tool import get_shell_tool

console = Console()

# ─── Repo Root ────────────────────────────────────────────────────────────────
REPO_ROOT = Path(__file__).parent.parent.resolve()


# ─── LLM Setup ────────────────────────────────────────────────────────────────


def build_llm():
    """
    Build the LLM client. Uses AWS Bedrock as the primary provider.

    Supports two modes via env var AGENT_LLM_PROVIDER:
      - "bedrock" (default): Uses langchain-aws ChatBedrockConverse.
        Auth via standard AWS credentials (~/.aws/credentials or IAM role).
      - "openai": Uses langchain-openai ChatOpenAI.
        Set OPENAI_API_KEY or OPENAI_BASE_URL to point at Bedrock's
        OpenAI-compatible endpoint.
    """
    provider = os.environ.get("AGENT_LLM_PROVIDER", "bedrock").lower()

    if provider == "openai":
        from langchain_openai import ChatOpenAI

        return ChatOpenAI(
            model=os.environ.get("OPENAI_MODEL", "gpt-4o"),
            api_key=os.environ.get("OPENAI_API_KEY"),
            base_url=os.environ.get("OPENAI_BASE_URL"),  # Override for Bedrock endpoint
            temperature=0,
        )

    # Default: AWS Bedrock via ChatBedrockConverse (recommended)
    from langchain_aws import ChatBedrockConverse

    region = os.environ.get("AWS_REGION", "us-east-1")
    model_id = os.environ.get(
        "BEDROCK_MODEL_ID",
        "us.anthropic.claude-sonnet-4-5-20251101-v1:0",
    )

    console.print(f"[dim]LLM: AWS Bedrock / {model_id} ({region})[/dim]")

    return ChatBedrockConverse(
        model=model_id,
        region_name=region,
        temperature=0,
        max_tokens=8192,
    )


# ─── System Prompt ────────────────────────────────────────────────────────────


def load_system_prompt() -> str:
    """Load AGENT.md from the repo root as the system prompt."""
    agent_md = REPO_ROOT / "AGENT.md"
    if not agent_md.exists():
        console.print("[yellow]Warning: AGENT.md not found. Using minimal system prompt.[/yellow]")
        return "You are an expert analytics engineer working with dbt and Databricks."

    return agent_md.read_text()


def load_skill(skill_name: str) -> str:
    """Load a skill file from agent/skills/ and return its contents."""
    skill_path = Path(__file__).parent / "skills" / f"{skill_name}.md"
    if not skill_path.exists():
        return f"Skill '{skill_name}' not found."
    return skill_path.read_text()


# ─── Tool Registry ────────────────────────────────────────────────────────────


def build_tools() -> list:
    """Assemble all LangChain tools available to the agent."""
    tools = []

    # File management (sandboxed to repo root)
    tools.extend(get_file_tools(root_dir=str(REPO_ROOT)))

    # Shell tool (restricted to dbt, git commands)
    tools.append(get_shell_tool(cwd=str(REPO_ROOT)))

    # Databricks SQL tools
    databricks_host = os.environ.get("DATABRICKS_HOST")
    databricks_token = os.environ.get("DATABRICKS_TOKEN")
    databricks_http_path = os.environ.get("DATABRICKS_HTTP_PATH")

    if all([databricks_host, databricks_token, databricks_http_path]):
        tools.append(
            DatabricksSQLTool(
                host=databricks_host,
                token=databricks_token,
                http_path=databricks_http_path,
                catalog=os.environ.get("DATABRICKS_CATALOG", "supercharged_analyst"),
            )
        )
        tools.append(
            DatabricksSchemaDiscoveryTool(
                host=databricks_host,
                token=databricks_token,
                http_path=databricks_http_path,
                catalog=os.environ.get("DATABRICKS_CATALOG", "supercharged_analyst"),
            )
        )
    else:
        console.print(
            "[yellow]Warning: DATABRICKS_HOST/TOKEN/HTTP_PATH not set. "
            "Databricks SQL tools disabled.[/yellow]"
        )

    # dbt manifest tool (reads local manifest.json)
    manifest_path = REPO_ROOT / "02_dbt" / "target" / "manifest.json"
    tools.append(ManifestTool(manifest_path=str(manifest_path)))

    return tools


# ─── Agent ────────────────────────────────────────────────────────────────────


def run_agent():
    """Start the interactive LangGraph ReAct agent loop."""
    console.print(
        Panel.fit(
            "[bold cyan]Supercharged Analyst[/bold cyan]\n"
            "[dim]AWS + Databricks + LangChain[/dim]",
            border_style="cyan",
        )
    )

    llm = build_llm()
    tools = build_tools()
    system_prompt = load_system_prompt()

    console.print(f"[dim]Loaded {len(tools)} tools: {', '.join(t.name for t in tools)}[/dim]")
    console.print("[dim]Type 'exit' or 'quit' to stop. Type 'skill:<name>' to load a skill.[/dim]\n")

    # Build the LangGraph ReAct agent
    agent = create_react_agent(
        model=llm,
        tools=tools,
        prompt=system_prompt,
    )

    # ─── Interactive loop ────────────────────────────────────────────────────
    while True:
        try:
            user_input = Prompt.ask("[bold green]You[/bold green]")
        except (KeyboardInterrupt, EOFError):
            console.print("\n[dim]Goodbye.[/dim]")
            break

        if user_input.strip().lower() in ("exit", "quit"):
            console.print("[dim]Goodbye.[/dim]")
            break

        # Skill shortcut: "skill:add_data_source" injects the skill into the message
        if user_input.strip().startswith("skill:"):
            skill_name = user_input.strip().split(":", 1)[1].strip()
            skill_content = load_skill(skill_name)
            user_input = f"Please follow this skill:\n\n{skill_content}"
            console.print(f"[dim]Injected skill: {skill_name}[/dim]")

        if not user_input.strip():
            continue

        # Invoke the agent
        console.print("\n[bold yellow]Agent[/bold yellow]")
        try:
            result = agent.invoke(
                {"messages": [HumanMessage(content=user_input)]}
            )
            # Print the final response
            final_message = result["messages"][-1]
            console.print(final_message.content)
        except Exception as e:
            console.print(f"[red]Error: {e}[/red]")

        console.print()


# ─── Entrypoint ───────────────────────────────────────────────────────────────

if __name__ == "__main__":
    run_agent()
