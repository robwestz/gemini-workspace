#!/usr/bin/env bash
# Usage: ./scripts/headless/sandbox-test.sh "pytest tests/" [iterations] [branch]
# Runs command N times, collects timing, reports stats.
#
# Arguments:
#   $1 - Command to benchmark (required)
#   $2 - Number of iterations (default: 3)
#   $3 - Branch to checkout before running (optional)
#
# Output: Timing statistics (mean, median, min, max, std dev)

set -euo pipefail

COMMAND="${1:?Usage: $0 \"command\" [iterations] [branch]}"
ITERATIONS="${2:-3}"
BRANCH="${3:-}"

# Switch branch if specified
if [[ -n "$BRANCH" ]]; then
    echo "==> Checking out branch: $BRANCH"
    git checkout "$BRANCH" 2>/dev/null || {
        echo "ERROR: Failed to checkout branch '$BRANCH'"
        exit 1
    }
fi

echo "==> Running benchmark: $COMMAND"
echo "==> Iterations: $ITERATIONS"
echo ""

declare -a TIMES
declare -a EXIT_CODES
SUCCESSES=0

for i in $(seq 1 "$ITERATIONS"); do
    echo "--- Iteration $i/$ITERATIONS ---"
    START=$(date +%s%N)

    set +e
    eval "$COMMAND" > /dev/null 2>&1
    CODE=$?
    set -e

    END=$(date +%s%N)
    ELAPSED=$(echo "scale=4; ($END - $START) / 1000000000" | bc)

    TIMES+=("$ELAPSED")
    EXIT_CODES+=("$CODE")

    if [[ $CODE -eq 0 ]]; then
        ((SUCCESSES++)) || true
        echo "  Result: PASS (${ELAPSED}s)"
    else
        echo "  Result: FAIL exit=$CODE (${ELAPSED}s)"
    fi
done

echo ""
echo "==> Results"
echo "Command: $COMMAND"
echo "Iterations: $ITERATIONS"
echo "Success rate: $SUCCESSES/$ITERATIONS"

# Calculate statistics using awk
echo "${TIMES[@]}" | tr ' ' '\n' | awk '
BEGIN { n=0; sum=0; min=999999; max=0 }
{
    n++
    sum += $1
    vals[n] = $1
    if ($1 < min) min = $1
    if ($1 > max) max = $1
}
END {
    mean = sum / n
    # Median
    for (i = 1; i <= n; i++)
        for (j = i+1; j <= n; j++)
            if (vals[i] > vals[j]) { t=vals[i]; vals[i]=vals[j]; vals[j]=t }
    if (n % 2 == 1)
        median = vals[int(n/2)+1]
    else
        median = (vals[n/2] + vals[n/2+1]) / 2
    # Std dev
    sumsq = 0
    for (i = 1; i <= n; i++)
        sumsq += (vals[i] - mean)^2
    stddev = sqrt(sumsq / n)

    printf "Mean:   %.4fs\n", mean
    printf "Median: %.4fs\n", median
    printf "Min:    %.4fs\n", min
    printf "Max:    %.4fs\n", max
    printf "StdDev: %.4fs\n", stddev
}'

echo ""
echo "Exit codes: ${EXIT_CODES[*]}"
