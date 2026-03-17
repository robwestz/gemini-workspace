#!/bin/bash
set -euo pipefail

WORKSPACE="C:/Users/robin/workspace/gemini-workspace"
BACKEND_URL="http://127.0.0.1:8000"

echo "========================================="
echo "  WORKSPACE HEALTH CHECK"
echo "  $(date '+%Y-%m-%d %H:%M')"
echo "========================================="
echo ""

# Check ADK backend
echo -n "ADK Backend: "
if curl -sf "$BACKEND_URL/.well-known/agent.json" > /dev/null 2>&1; then
    echo "UP"
else
    echo "DOWN"
fi

# Check Git status
echo -n "Git Status: "
cd "$WORKSPACE"
if git diff --quiet 2>/dev/null; then
    echo "CLEAN"
else
    echo "DIRTY ($(git diff --stat | tail -1))"
fi

# Check memory files
echo -n "Memory System: "
if [ -f "$WORKSPACE/memory/log.md" ] && [ -f "$WORKSPACE/memory/lessons.md" ]; then
    echo "OK"
else
    echo "MISSING FILES"
fi

# Check database
echo -n "Session DB: "
if [ -f "$WORKSPACE/data/sessions.db" ]; then
    echo "OK ($(du -h "$WORKSPACE/data/sessions.db" | cut -f1))"
else
    echo "NOT CREATED YET"
fi

echo ""
echo "========================================="
echo "  End Health Check"
echo "========================================="
