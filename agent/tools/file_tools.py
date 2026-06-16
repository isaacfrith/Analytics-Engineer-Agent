"""
agent/tools/file_tools.py — Sandboxed file management tools.

Wraps LangChain's FileManagementToolkit and restricts all file operations
to a specific root directory (the repo root). This prevents the agent from
reading or writing arbitrary files outside the project sandbox.

Tools provided:
  - read_file: Read any file within the sandbox
  - write_file: Write/create a file within the sandbox
  - list_directory: List files in a directory within the sandbox
  - copy_file: Copy a file within the sandbox
  - move_file: Move/rename a file within the sandbox
  - file_delete: Delete a file within the sandbox
  - file_search: Search for files matching a pattern
"""

import os
from pathlib import Path
from typing import Optional

from langchain.tools import Tool
from langchain_community.tools.file_management import (
    CopyFileTool,
    DeleteFileTool,
    FileSearchTool,
    ListDirectoryTool,
    MoveFileTool,
    ReadFileTool,
    WriteFileTool,
)


def get_file_tools(root_dir: str) -> list:
    """
    Return a list of file management tools sandboxed to root_dir.

    Args:
        root_dir: Absolute path to the sandbox directory (repo root).
                  All file operations will be restricted to this directory.
    """
    root = Path(root_dir).resolve()

    # All FileManagementToolkit tools accept a root_dir argument that
    # sandboxes them to that directory. Attempts to path-traverse outside
    # the root will raise PermissionError.
    tools = [
        ReadFileTool(root_dir=str(root)),
        WriteFileTool(root_dir=str(root)),
        ListDirectoryTool(root_dir=str(root)),
        CopyFileTool(root_dir=str(root)),
        MoveFileTool(root_dir=str(root)),
        DeleteFileTool(root_dir=str(root)),
        FileSearchTool(root_dir=str(root)),
    ]

    return tools
