#!/bin/bash
set -euo pipefail

WORKSPACE="C:/Users/robin/workspace/gemini-workspace"
cd "$WORKSPACE"

gemini -p "Generate a daily status report. Read memory/log.md for recent activity, memory/metrics/ for performance data, and memory/lessons.md for new insights. Format as a concise markdown report with sections: Completed, In Progress, Blocked, Metrics Summary, Lessons Learned." \
  --approval-mode plan
