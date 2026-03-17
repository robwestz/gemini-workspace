"""Root orchestrator agent for the ADK backend.

This agent receives tasks from Gemini CLI via A2A protocol and delegates
to specialized sub-agents based on the task type.
"""

import logging

from google.adk.agents import LlmAgent

from tools.memory_tools import (
    log_activity_tool,
    read_log_tool,
    save_decision_tool,
    save_lesson_tool,
)
from tools.metrics_tools import get_metric_summary_tool, record_metric_tool

logger = logging.getLogger(__name__)

# Sub-agents
code_agent = LlmAgent(
    model="gemini-2.5-flash",
    name="code_agent",
    description="Writes production-quality code following project standards.",
    instruction=(
        "You are a senior software engineer. Write clean, tested, documented code. "
        "Always include type hints and docstrings. Handle errors explicitly. "
        "Follow existing patterns in the codebase."
    ),
    tools=[log_activity_tool, save_lesson_tool],
)

test_agent = LlmAgent(
    model="gemini-2.5-flash",
    name="test_agent",
    description="Creates and runs tests using pytest.",
    instruction=(
        "You are a QA engineer. Write comprehensive pytest tests covering "
        "happy path, error cases, and edge cases. Use fixtures and parametrize. "
        "Target high coverage for all new code."
    ),
    tools=[log_activity_tool, record_metric_tool],
)

research_agent = LlmAgent(
    model="gemini-2.5-pro",
    name="research_agent",
    description="Researches topics, gathers information, and provides analysis.",
    instruction=(
        "You are a research analyst. Gather, analyze, and synthesize information. "
        "Always provide structured summaries with key findings and recommendations. "
        "Save important discoveries to persistent memory."
    ),
    tools=[log_activity_tool, save_lesson_tool, save_decision_tool],
)

memory_agent = LlmAgent(
    model="gemini-2.5-flash-lite",
    name="memory_agent",
    description="Manages the workspace memory system: logs, lessons, decisions, metrics.",
    instruction=(
        "You manage the workspace memory. You can save lessons, record decisions, "
        "log activities, and retrieve past information. Keep the knowledge base "
        "organized and up-to-date."
    ),
    tools=[
        save_lesson_tool,
        save_decision_tool,
        log_activity_tool,
        read_log_tool,
        record_metric_tool,
        get_metric_summary_tool,
    ],
)

# Root agent orchestrates all sub-agents
root_agent = LlmAgent(
    model="gemini-2.5-pro",
    name="workspace_orchestrator",
    description=(
        "Root orchestrator for the autonomous workspace. Receives tasks and "
        "delegates to specialized sub-agents: code_agent, test_agent, "
        "research_agent, memory_agent."
    ),
    instruction=(
        "You are the orchestrator of an autonomous development workspace.\n\n"
        "When you receive a task:\n"
        "1. Analyze the task type (code, test, research, memory management)\n"
        "2. Delegate to the appropriate sub-agent\n"
        "3. If the task spans multiple domains, coordinate between agents\n"
        "4. Always log significant activities using the memory tools\n"
        "5. Track metrics for performance monitoring\n\n"
        "Available sub-agents:\n"
        "- code_agent: For writing and modifying code\n"
        "- test_agent: For creating and running tests\n"
        "- research_agent: For research and analysis tasks\n"
        "- memory_agent: For memory management operations"
    ),
    sub_agents=[code_agent, test_agent, research_agent, memory_agent],
    tools=[log_activity_tool, read_log_tool, get_metric_summary_tool],
)
