#!/usr/bin/env bash
# trust-report.sh — Outputs a formatted trust report by reading metrics files directly.
# Usage: bash scripts/trust-report.sh [workspace_root]
#
# Reads failures.jsonl and metrics.jsonl, calculates success rate,
# consecutive successes, failure recency, and outputs trust level.

set -euo pipefail

WORKSPACE_ROOT="${1:-${WORKSPACE_ROOT:-C:/Users/robin/workspace/gemini-workspace}}"
METRICS_DIR="${WORKSPACE_ROOT}/memory/metrics"
FAILURES_FILE="${METRICS_DIR}/failures.jsonl"
METRICS_FILE="${METRICS_DIR}/metrics.jsonl"
PERFORMANCE_FILE="${METRICS_DIR}/performance.jsonl"

# --- Helpers ---

count_lines() {
    local file="$1"
    if [[ -f "$file" ]]; then
        wc -l < "$file" | tr -d ' '
    else
        echo 0
    fi
}

get_last_failure_timestamp() {
    if [[ ! -f "$FAILURES_FILE" ]]; then
        echo ""
        return
    fi
    tail -1 "$FAILURES_FILE" 2>/dev/null | python3 -c "
import sys, json
try:
    data = json.loads(sys.stdin.read().strip())
    print(data.get('timestamp', ''))
except:
    print('')
" 2>/dev/null || echo ""
}

days_since() {
    local ts="$1"
    if [[ -z "$ts" ]]; then
        echo ""
        return
    fi
    python3 -c "
from datetime import datetime
try:
    ts = datetime.fromisoformat('$ts')
    delta = datetime.now() - ts
    print(f'{delta.total_seconds() / 86400:.1f}')
except:
    print('')
" 2>/dev/null || echo ""
}

# --- Main ---

echo "============================================"
echo "  TRUST REPORT — $(date '+%Y-%m-%d %H:%M')"
echo "============================================"
echo ""

# Count operations
TOTAL_FAILURES=$(count_lines "$FAILURES_FILE")
TOTAL_METRICS=$(count_lines "$METRICS_FILE")
TOTAL_PERFORMANCE=$(count_lines "$PERFORMANCE_FILE")
TOTAL_OPS=$(( TOTAL_METRICS + TOTAL_FAILURES ))

echo "Operations Summary:"
echo "  Total operations:  ${TOTAL_OPS}"
echo "  Metric entries:    ${TOTAL_METRICS}"
echo "  Performance entries: ${TOTAL_PERFORMANCE}"
echo "  Failure entries:   ${TOTAL_FAILURES}"

# Calculate success rate
if [[ "$TOTAL_OPS" -gt 0 ]]; then
    SUCCESSES=$(( TOTAL_OPS - TOTAL_FAILURES ))
    # Use python for floating point
    SUCCESS_RATE=$(python3 -c "print(f'{${SUCCESSES}/${TOTAL_OPS}:.3f}')" 2>/dev/null || echo "0.000")
    SUCCESS_PCT=$(python3 -c "print(f'{${SUCCESSES}/${TOTAL_OPS}*100:.1f}')" 2>/dev/null || echo "0.0")
else
    SUCCESS_RATE="0.000"
    SUCCESS_PCT="0.0"
fi

echo "  Success rate:      ${SUCCESS_PCT}% (${SUCCESS_RATE})"
echo ""

# Failure recency
LAST_FAILURE_TS=$(get_last_failure_timestamp)
DAYS_SINCE=$(days_since "$LAST_FAILURE_TS")

echo "Failure Recency:"
if [[ -n "$DAYS_SINCE" ]]; then
    echo "  Last failure:      ${DAYS_SINCE} days ago"
    echo "  Last failure at:   ${LAST_FAILURE_TS}"
else
    echo "  Last failure:      N/A (no failures recorded)"
fi
echo ""

# Calculate trust score using Python for the formula
TRUST_INFO=$(python3 -c "
import json, sys
from datetime import datetime, timedelta

success_rate = float('${SUCCESS_RATE}')
total_ops = int('${TOTAL_OPS}')
total_failures = int('${TOTAL_FAILURES}')

# Streak: count consecutive successes from end of merged timeline
streak = 0
events = []

metrics_file = '${METRICS_FILE}'
failures_file = '${FAILURES_FILE}'

try:
    with open(metrics_file, 'r') as f:
        for line in f:
            line = line.strip()
            if line:
                try:
                    d = json.loads(line)
                    events.append((d.get('timestamp', ''), False))
                except:
                    pass
except FileNotFoundError:
    pass

try:
    with open(failures_file, 'r') as f:
        for line in f:
            line = line.strip()
            if line:
                try:
                    d = json.loads(line)
                    events.append((d.get('timestamp', ''), True))
                except:
                    pass
except FileNotFoundError:
    pass

events.sort(key=lambda e: e[0])
for ts, is_failure in reversed(events):
    if is_failure:
        break
    streak += 1

# Recency
days_since = None
if '${DAYS_SINCE}':
    try:
        days_since = float('${DAYS_SINCE}')
    except:
        pass

# Formula
success_comp = success_rate * 0.4
streak_bonus = min(streak / 50, 1.0)
streak_comp = streak_bonus * 0.3

if days_since is None:
    recency_bonus = 1.0
elif days_since >= 7:
    recency_bonus = 1.0
else:
    recency_bonus = days_since / 7.0
recency_comp = recency_bonus * 0.3

trust_score = success_comp + streak_comp + recency_comp
trust_score = max(0.0, min(1.0, trust_score))

if trust_score < 0.3:
    level = 'RESTRICTED'
elif trust_score < 0.6:
    level = 'SUPERVISED'
elif trust_score < 0.85:
    level = 'AUTONOMOUS'
else:
    level = 'FULL_TRUST'

print(f'{trust_score:.3f}')
print(f'{level}')
print(f'{streak}')
print(f'{success_comp:.3f}')
print(f'{streak_comp:.3f}')
print(f'{recency_comp:.3f}')
" 2>/dev/null || echo -e "0.000\nRESTRICTED\n0\n0.000\n0.000\n0.000")

# Parse multi-line output
TRUST_SCORE=$(echo "$TRUST_INFO" | sed -n '1p')
TRUST_LEVEL=$(echo "$TRUST_INFO" | sed -n '2p')
STREAK=$(echo "$TRUST_INFO" | sed -n '3p')
SUCCESS_COMP=$(echo "$TRUST_INFO" | sed -n '4p')
STREAK_COMP=$(echo "$TRUST_INFO" | sed -n '5p')
RECENCY_COMP=$(echo "$TRUST_INFO" | sed -n '6p')

echo "Trust Score:"
echo "  Score:             ${TRUST_SCORE}"
echo "  Level:             ${TRUST_LEVEL}"
echo "  Consecutive OK:    ${STREAK}"
echo ""
echo "Score Breakdown:"
echo "  Success (x0.4):    ${SUCCESS_COMP}"
echo "  Streak  (x0.3):   ${STREAK_COMP}"
echo "  Recency (x0.3):   ${RECENCY_COMP}"
echo ""

# Top failure types
if [[ -f "$FAILURES_FILE" ]] && [[ "$TOTAL_FAILURES" -gt 0 ]]; then
    echo "Top Failure Types:"
    python3 -c "
import json
from collections import Counter

counts = Counter()
with open('${FAILURES_FILE}', 'r') as f:
    for line in f:
        line = line.strip()
        if line:
            try:
                d = json.loads(line)
                key = f\"{d.get('error_type', 'Unknown')} in {d.get('tool_name', 'unknown')}\"
                counts[key] += 1
            except:
                pass

for error, count in counts.most_common(5):
    print(f'  {error}: {count}x')
" 2>/dev/null || echo "  (could not parse failure data)"
    echo ""
fi

echo "============================================"
echo "  Report complete."
echo "============================================"
