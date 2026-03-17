"""Custom tools for memory management in the ADK backend."""

import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Optional

from google.adk.tools import FunctionTool
from google.adk.tools.tool_context import ToolContext  # Alias for google.adk.agents.context.Context

from config import config

logger = logging.getLogger(__name__)


async def save_lesson(
    category: str,
    lesson: str,
    context_info: Optional[str] = None,
    tool_context: Optional[ToolContext] = None,
) -> str:
    """Save a learned lesson to the persistent lessons file.

    Args:
        category: Category of the lesson (e.g., 'architecture', 'errors', 'performance').
        lesson: The lesson text to save.
        context_info: Optional additional context about when/why this was learned.

    Returns:
        Confirmation message.
    """
    lessons_file = config.workspace_root / "memory" / "lessons.md"
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M")

    entry = f"\n- [{timestamp}] {lesson}"
    if context_info:
        entry += f" (Context: {context_info})"

    try:
        content = lessons_file.read_text(encoding="utf-8")
        section_header = f"## {category}"
        if section_header in content:
            idx = content.index(section_header) + len(section_header)
            next_section = content.find("\n## ", idx)
            if next_section == -1:
                content += entry
            else:
                content = content[:next_section] + entry + "\n" + content[next_section:]
        else:
            content += f"\n\n{section_header}\n{entry}\n"

        lessons_file.write_text(content, encoding="utf-8")
        return f"Lesson saved to {category}: {lesson[:50]}..."
    except IOError as e:
        return f"Error saving lesson: {e}"


async def save_decision(
    title: str,
    decision: str,
    alternatives: str,
    rationale: str,
    constraints: Optional[str] = None,
    reversibility: Optional[str] = None,
    tool_context: Optional[ToolContext] = None,
) -> str:
    """Record an architectural or design decision.

    Args:
        title: Short title for the decision.
        decision: What was decided.
        alternatives: What alternatives were considered.
        rationale: Why this decision was made.
        constraints: Any constraints that influenced the decision.
        reversibility: What would cause this decision to be revisited.

    Returns:
        Path to the created decision file.
    """
    decisions_dir = config.workspace_root / "memory" / "decisions"
    decisions_dir.mkdir(parents=True, exist_ok=True)

    date = datetime.now().strftime("%Y-%m-%d")
    slug = title.lower().replace(" ", "-")[:40]
    filename = f"{date}-{slug}.md"

    content = f"""# {title}

**Date:** {date}
**Status:** Active

## Decision
{decision}

## Alternatives Considered
{alternatives}

## Rationale
{rationale}

## Constraints
{constraints or 'None noted.'}

## Reversibility
{reversibility or 'Revisit if requirements change significantly.'}
"""

    filepath = decisions_dir / filename
    filepath.write_text(content, encoding="utf-8")
    return f"Decision recorded: {filepath}"


async def log_session_activity(
    activity: str,
    tags: Optional[str] = None,
    tool_context: Optional[ToolContext] = None,
) -> str:
    """Log an activity to the session log.

    Args:
        activity: Description of what happened.
        tags: Optional comma-separated tags.

    Returns:
        Confirmation message.
    """
    log_file = config.workspace_root / "memory" / "log.md"
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M")

    tag_str = ""
    if tags:
        tag_str = " " + " ".join(f"@{t.strip()}" for t in tags.split(","))

    entry = f"- [{timestamp}]{tag_str} {activity}\n"

    try:
        content = log_file.read_text(encoding="utf-8")
        content += entry
        log_file.write_text(content, encoding="utf-8")
        return f"Logged: {activity[:50]}..."
    except IOError as e:
        return f"Error logging activity: {e}"


async def read_recent_log(
    num_entries: int = 10,
    tool_context: Optional[ToolContext] = None,
) -> str:
    """Read the most recent entries from the session log.

    Args:
        num_entries: Number of recent entries to return.

    Returns:
        The most recent log entries.
    """
    log_file = config.workspace_root / "memory" / "log.md"
    try:
        content = log_file.read_text(encoding="utf-8")
        lines = [line for line in content.split("\n") if line.strip().startswith("- [")]
        recent = lines[-num_entries:] if len(lines) > num_entries else lines
        return "\n".join(recent) if recent else "No log entries found."
    except IOError as e:
        return f"Error reading log: {e}"


# Export as FunctionTools
save_lesson_tool = FunctionTool(func=save_lesson)
save_decision_tool = FunctionTool(func=save_decision)
log_activity_tool = FunctionTool(func=log_session_activity)
read_log_tool = FunctionTool(func=read_recent_log)
