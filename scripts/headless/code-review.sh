#!/bin/bash
set -euo pipefail

TARGET="${1:-.}"
WORKSPACE="C:/Users/robin/workspace/gemini-workspace"
cd "$WORKSPACE"

gemini -p "Review the code in @${TARGET} for quality issues. Check for bugs, security issues, performance problems, and style violations. Output a structured report with severity levels (CRITICAL/WARNING/SUGGESTION)." \
  --output-format json \
  --approval-mode plan
