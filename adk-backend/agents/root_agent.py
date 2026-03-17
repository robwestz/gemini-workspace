"""Root orchestrator agent for the ADK backend.

This agent receives tasks from Gemini CLI via A2A protocol and delegates
to specialized sub-agents based on the task type.

Game-changer capabilities:
1. Self-healing: analyzes failures, generates guardrails automatically
2. Trust escalation: earns autonomy through demonstrated competence
3. Cross-project knowledge: shares lessons across workspaces
4. Cognitive continuity: full context briefings across sessions
5. Intent-preserving refactoring: validates changes against decision journal
6. Learning quality gates: dynamic thresholds from historical data
7. Model cost arbitrage: routes tasks to cheapest sufficient model
8. Pattern-driven incidents: matches new errors against historical fixes
9. Living documentation: contextual docs from decision history
10. Sandbox hypothesis testing: A/B benchmarking before commits
"""

import logging

from google.adk.agents import LlmAgent

# Core tools
from tools.memory_tools import (
    log_activity_tool,
    read_log_tool,
    save_decision_tool,
    save_lesson_tool,
)
from tools.metrics_tools import get_metric_summary_tool, record_metric_tool

# Game-changer tools
from tools.intelligence_tools import (
    analyze_heal_tool,
    cost_report_tool,
    model_routing_tool,
    trust_status_tool,
)
from tools.knowledge_tools import (
    export_knowledge_tool,
    intent_check_tool,
    search_knowledge_tool,
    session_briefing_tool,
    stale_decisions_tool,
)
from tools.automation_tools import (
    benchmark_tool,
    evaluate_gate_tool,
    failure_trends_tool,
    file_docs_tool,
    gate_stats_tool,
    match_pattern_tool,
)

logger = logging.getLogger(__name__)

# Sub-agents with enriched tool sets

code_agent = LlmAgent(
    model="gemini-2.5-flash",
    name="code_agent",
    description="Writes production-quality code following project standards.",
    instruction=(
        "You are a senior software engineer. Write clean, tested, documented code. "
        "Always include type hints and docstrings. Handle errors explicitly. "
        "Follow existing patterns in the codebase.\n\n"
        "Before making changes, use intent_check to verify compatibility with "
        "existing architectural decisions. After writing code, use evaluate_gate "
        "to check quality. Use model_routing to pick the right model for subtasks."
    ),
    tools=[
        log_activity_tool,
        save_lesson_tool,
        intent_check_tool,
        evaluate_gate_tool,
        model_routing_tool,
    ],
)

test_agent = LlmAgent(
    model="gemini-2.5-flash",
    name="test_agent",
    description="Creates and runs tests using pytest, with learning quality gates.",
    instruction=(
        "You are a QA engineer. Write comprehensive pytest tests covering "
        "happy path, error cases, and edge cases. Use fixtures and parametrize. "
        "Target high coverage for all new code.\n\n"
        "Use evaluate_gate to check if tests meet dynamic quality thresholds. "
        "Use benchmark to measure test suite performance. Record results with "
        "record_metric for historical tracking."
    ),
    tools=[
        log_activity_tool,
        record_metric_tool,
        evaluate_gate_tool,
        gate_stats_tool,
        benchmark_tool,
    ],
)

research_agent = LlmAgent(
    model="gemini-2.5-pro",
    name="research_agent",
    description="Researches topics, gathers information, provides analysis, and searches cross-project knowledge.",
    instruction=(
        "You are a research analyst. Gather, analyze, and synthesize information. "
        "Always provide structured summaries with key findings and recommendations. "
        "Save important discoveries to persistent memory.\n\n"
        "Use search_knowledge to find relevant prior knowledge before starting "
        "new research. Use export_knowledge to share findings across projects. "
        "Generate file_docs for contextual documentation of findings."
    ),
    tools=[
        log_activity_tool,
        save_lesson_tool,
        save_decision_tool,
        search_knowledge_tool,
        export_knowledge_tool,
        file_docs_tool,
    ],
)

memory_agent = LlmAgent(
    model="gemini-2.5-flash-lite",
    name="memory_agent",
    description=(
        "Manages the workspace memory system: logs, lessons, decisions, metrics, "
        "knowledge graph, session continuity, and cross-project sync."
    ),
    instruction=(
        "You manage the workspace memory. You can save lessons, record decisions, "
        "log activities, and retrieve past information. Keep the knowledge base "
        "organized and up-to-date.\n\n"
        "Use session_briefing to generate comprehensive context for new sessions. "
        "Use search_knowledge to find related lessons. Use stale_decisions to "
        "identify decisions that need review. Use intent_check when validating "
        "proposed changes against the decision journal."
    ),
    tools=[
        save_lesson_tool,
        save_decision_tool,
        log_activity_tool,
        read_log_tool,
        record_metric_tool,
        get_metric_summary_tool,
        search_knowledge_tool,
        session_briefing_tool,
        stale_decisions_tool,
        intent_check_tool,
        export_knowledge_tool,
    ],
)

# Intelligence agent — new sub-agent for self-healing and trust management
intelligence_agent = LlmAgent(
    model="gemini-2.5-flash",
    name="intelligence_agent",
    description=(
        "Manages system intelligence: self-healing from failures, trust level "
        "monitoring, model cost optimization, and incident pattern matching."
    ),
    instruction=(
        "You are the intelligence layer of the workspace. Your responsibilities:\n\n"
        "1. Self-healing: Run analyze_heal to detect failure patterns and auto-generate "
        "guardrails. Do this proactively when failure counts rise.\n"
        "2. Trust management: Monitor trust_status to track system reliability. "
        "Recommend policy changes based on demonstrated competence.\n"
        "3. Cost optimization: Use model_routing and cost_report to ensure tasks "
        "use the cheapest sufficient model. Flag unnecessary Pro usage.\n"
        "4. Incident response: Use match_pattern and failure_trends to find "
        "historical solutions. Escalate truly novel failures.\n\n"
        "Always log significant findings with log_activity and save new insights "
        "with save_lesson."
    ),
    tools=[
        analyze_heal_tool,
        trust_status_tool,
        model_routing_tool,
        cost_report_tool,
        match_pattern_tool,
        failure_trends_tool,
        log_activity_tool,
        save_lesson_tool,
        record_metric_tool,
    ],
)

# Root agent orchestrates all sub-agents
root_agent = LlmAgent(
    model="gemini-2.5-pro",
    name="workspace_orchestrator",
    description=(
        "Root orchestrator for the autonomous workspace. Receives tasks and "
        "delegates to specialized sub-agents: code_agent, test_agent, "
        "research_agent, memory_agent, intelligence_agent."
    ),
    instruction=(
        "You are the orchestrator of an autonomous development workspace with "
        "10 game-changing capabilities.\n\n"
        "When you receive a task:\n"
        "1. Check session_briefing for context from previous sessions\n"
        "2. Use model_routing to pick the right model tier for the task\n"
        "3. Analyze the task type and delegate to the appropriate sub-agent\n"
        "4. Before code changes, run intent_check against the decision journal\n"
        "5. After changes, run quality gates via evaluate_gate\n"
        "6. If something fails, check match_pattern for historical solutions\n"
        "7. Always log significant activities\n"
        "8. Periodically run analyze_heal and trust_status for self-improvement\n\n"
        "Available sub-agents:\n"
        "- code_agent: Writing and modifying code (with intent checking)\n"
        "- test_agent: Creating and running tests (with learning gates)\n"
        "- research_agent: Research and analysis (with knowledge search)\n"
        "- memory_agent: Memory management (with session continuity)\n"
        "- intelligence_agent: Self-healing, trust, cost optimization, incidents"
    ),
    sub_agents=[code_agent, test_agent, research_agent, memory_agent, intelligence_agent],
    tools=[
        log_activity_tool,
        read_log_tool,
        get_metric_summary_tool,
        session_briefing_tool,
        trust_status_tool,
        analyze_heal_tool,
        model_routing_tool,
        intent_check_tool,
        evaluate_gate_tool,
        match_pattern_tool,
    ],
)
