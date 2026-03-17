#!/bin/bash
set -euo pipefail

WORKSPACE="C:/Users/robin/workspace/gemini-workspace"
cd "$WORKSPACE"

echo "========================================="
echo "  WORKSPACE SESSION BRIEFING"
echo "  $(date '+%Y-%m-%d %H:%M')"
echo "========================================="
echo ""

# Recent log entries
echo "--- Recent Activity (last 5 entries) ---"
if [ -f "memory/log.md" ]; then
    grep "^- \[" memory/log.md | tail -5 || echo "No entries yet."
else
    echo "No log file found."
fi
echo ""

# Lessons count
echo "--- Knowledge Base ---"
if [ -f "memory/lessons.md" ]; then
    LESSON_COUNT=$(grep -c "^- \[" memory/lessons.md 2>/dev/null || echo "0")
    echo "Lessons recorded: $LESSON_COUNT"
else
    echo "No lessons file found."
fi
echo ""

# Decision count
echo "--- Decision Journal ---"
DECISION_COUNT=$(find memory/decisions -name "*.md" 2>/dev/null | wc -l || echo "0")
echo "Decisions recorded: $DECISION_COUNT"
echo ""

# Git status
echo "--- Git Status ---"
git status --short 2>/dev/null || echo "Not a git repo."
echo ""

# Backend status
echo "--- ADK Backend ---"
if curl -sf "http://127.0.0.1:8000/.well-known/agent.json" > /dev/null 2>&1; then
    echo "Status: RUNNING"
else
    echo "Status: NOT RUNNING"
    echo "Start with: ./scripts/start-backend.sh"
fi
echo ""

# Skills
echo "--- Available Skills ---"
find .gemini/skills -name "SKILL.md" -exec dirname {} \; 2>/dev/null | while read d; do basename "$d"; done || echo "None found."
echo ""

# Agents
echo "--- Custom Agents ---"
ls .gemini/agents/*.md 2>/dev/null | while read f; do basename "$f" .md; done || echo "None found."
echo ""

echo "========================================="
echo "  Ready. Use '/plan' for complex tasks."
echo "========================================="
