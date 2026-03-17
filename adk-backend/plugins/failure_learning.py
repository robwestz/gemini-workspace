"""Plugin that learns from tool/agent failures and records lessons."""

import json
import logging
from datetime import datetime
from typing import Optional

from google.adk.tools.base_tool import BaseTool
from google.adk.tools.tool_context import ToolContext

from config import config

logger = logging.getLogger(__name__)


class FailureLearningPlugin:
    """Captures tool and agent failures, analyzes them, and records lessons."""

    def __init__(self):
        self._failure_count = 0
        self._failure_log: list[dict] = []

    async def on_tool_error(
        self,
        tool: BaseTool,
        error: Exception,
        tool_context: Optional[ToolContext] = None,
    ) -> None:
        """Called when a tool execution fails."""
        self._failure_count += 1
        failure_entry = {
            "timestamp": datetime.now().isoformat(),
            "tool_name": getattr(tool, "name", str(tool)),
            "error_type": type(error).__name__,
            "error_message": str(error),
        }
        self._failure_log.append(failure_entry)

        failure_file = config.workspace_root / "memory" / "metrics" / "failures.jsonl"
        failure_file.parent.mkdir(parents=True, exist_ok=True)
        try:
            with open(failure_file, "a", encoding="utf-8") as f:
                f.write(json.dumps(failure_entry) + "\n")
        except IOError:
            logger.error(f"Could not write failure to log: {failure_entry}")

        logger.warning(
            f"Tool failure #{self._failure_count}: {failure_entry['tool_name']} - "
            f"{failure_entry['error_type']}: {failure_entry['error_message'][:100]}"
        )

    @property
    def total_failures(self) -> int:
        return self._failure_count

    @property
    def recent_failures(self) -> list[dict]:
        return self._failure_log[-10:]
