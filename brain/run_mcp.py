"""Starts the capybara's MCP server from any working directory.

MCP clients start servers by path and often cannot choose the working directory, while
the brain runs as the `src` package from brain/. This puts brain/ on the import path
first. See docs/mcp.md.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from src.capybara_mcp import main  # noqa: E402  (needs the path above)

main()
