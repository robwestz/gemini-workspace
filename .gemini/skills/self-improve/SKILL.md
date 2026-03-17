---
name: self-improve
description: Autonomous self-improvement cycle using intelligence tools and historical analysis
tools: [evaluate_quality_gate, get_gate_statistics, match_incident_pattern, get_failure_trends, generate_file_docs, run_benchmark]
---

# Self-Improvement Pipeline

Run a comprehensive self-improvement cycle to identify weaknesses, optimize performance, and tighten quality.

## Steps

### 1. Failure Trend Analysis
- Call `get_failure_trends(days=30)` to identify systemic issues
- If trend direction is "increasing", flag as urgent
- Identify the top 3 recurring failure patterns

### 2. Gate Performance Review
- Call `get_gate_statistics()` to review all quality gates
- For gates with pass rate below 70%, investigate root causes
- For gates that always pass (100%), consider tightening thresholds
- Apply any suggested improvements from the statistics report

### 3. Incident Pattern Mining
- Call `match_incident_pattern()` for each of the top failure types
- If similarity > 0.7 for known patterns, verify that guardrails are in place
- If new failure classes are discovered, propose new guardrails

### 4. Benchmark Validation
- Call `run_benchmark()` on critical workflows (tests, builds, deploys)
- Compare against previous benchmark results
- Flag any performance regressions (>10% slower)

### 5. Decision Staleness Check
- Call `generate_file_docs()` on key architecture files
- Review referenced decisions for staleness (older than 90 days with no re-validation)
- Flag decisions that may need revisiting based on changed context

### 6. Produce Self-Improvement Report
Compile findings into a structured report:
- **Health Score**: Overall system health (0-100)
- **Urgent Issues**: Failures trending upward, gates consistently failing
- **Optimization Opportunities**: Performance improvements, threshold adjustments
- **Guardrail Updates**: New guardrails to add based on discovered patterns
- **Stale Decisions**: Decisions that need human review
- **Action Items**: Prioritized list of recommended changes

## When to Run
- After every sprint/milestone completion
- When failure rate spikes above normal
- Before major releases
- Weekly as part of maintenance cycle
