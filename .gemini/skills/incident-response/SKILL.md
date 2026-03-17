---
name: incident-response
description: Pattern-driven incident response with historical matching and automated remediation
tools: [match_incident_pattern, get_failure_trends, evaluate_quality_gate, run_benchmark]
---

# Incident Response Pipeline

Respond to incidents using historical pattern matching for faster resolution.

## Steps

### 1. Match Against Historical Patterns
- Call `match_incident_pattern(error_type, error_message, tool_name)` with the incoming incident details
- Review returned matches sorted by similarity score

### 2. High-Confidence Match (similarity > 0.7)
If a strong match is found:
- Review the `suggested_actions` from the pattern match
- Apply the known fix from previous resolution
- Verify the fix by running the relevant quality gate via `evaluate_quality_gate()`
- If the fix works, record the resolution and move to step 5
- If the fix fails, proceed to step 3

### 3. No Match or Fix Failed — Full Investigation
If no strong match exists or the suggested fix did not resolve the issue:
- Analyze the error message for root cause indicators
- Check related failure trends via `get_failure_trends()` to see if this is part of a larger pattern
- Run targeted benchmarks via `run_benchmark()` if the issue might be performance-related
- Document findings and proposed fix

### 4. Apply Fix and Validate
- Implement the identified fix
- Run all relevant quality gates to confirm no regressions
- If the fix introduces new issues, roll back and document the conflict

### 5. Record Incident Metrics
After resolution:
- Record the gate result via the quality gate evaluation
- The failure is automatically logged to `memory/metrics/failures.jsonl` by the failure learning plugin
- Document the resolution approach for future pattern matching

### 6. Update Guardrails
If this represents a new failure class:
- Add a new guardrail entry to prevent recurrence
- Update the relevant SKILL.md or goal with the lesson learned
- If the failure pattern has occurred 3+ times, propose an automated pre-check

## Severity Levels

| Level | Criteria | Response Time |
|-------|----------|---------------|
| P0 | System down, data loss risk | Immediate |
| P1 | Feature broken, workaround exists | Within 1 hour |
| P2 | Degraded performance, no data loss | Within 4 hours |
| P3 | Minor issue, cosmetic | Next sprint |

## Escalation
- If no pattern match and no fix found within 30 minutes, escalate to human review
- If the same incident recurs 3+ times in 7 days, flag as systemic and trigger self-improve skill
