#!/bin/bash
set -euo pipefail

WORKSPACE="C:/Users/robin/workspace/gemini-workspace"
cd "$WORKSPACE"

TEST_OUTPUT=$(python -m pytest adk-backend/tests/ -v --tb=short 2>&1) || true

echo "$TEST_OUTPUT" | gemini -p "Analyze these test results. If there are failures, explain the root cause and suggest fixes. Output a JSON summary with: total_tests, passed, failed, failure_details[]." \
  --output-format json
