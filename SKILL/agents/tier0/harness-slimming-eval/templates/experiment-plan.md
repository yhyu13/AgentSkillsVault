# Agent harness experiment plan

## Decision and controls

- Workload and decision owner
- Candidate change, alternative when media is required, and smallest reversible rollout
- Model snapshot, reasoning budget, prompt and schema versions by arm
- Control ID linked to environment, state reset, cache cohort, pricing, permissions and retry manifest
- Authorization controls, policy verifier, and evidence location
- Primary metric and threshold, quality tolerance, and hard stops
- Quality analysis method, maximum tolerable loss (pp), and confidence level
- Independent task counts per required family and population sampling or weighting plan

## Frozen cases

| Case ID | Family | Critical? | Verifier and expected artifact | Fixture revision | Repeat count |
| --- | --- | --- | --- | --- | --- |
| | | | | | |

Interleave order and retain both attempts per case and replicate. Record unusable blocks with reasons. Rebuild both halves where results depend on matched conditions.

## Readout

| Scope | Attempts per arm | Verified successes A/B | A only / B only | USD per attempt A/B | USD per success A/B | p95 latency A/B |
| --- | --- | --- | --- | --- | --- | --- |
| Overall | | | | | | |
| Per family | | | | | | |

Record paired uncertainty, verification evidence, a mismatched trace pair, cache and telemetry limitations, decision, monitor and rollback trigger.

Record mean model turns, tool calls, and tool-output bytes by arm where available. Report missing telemetry by family if it changes interpretation. Include the planned and achieved independent task counts, lower bound, margin and whether the inference is conclusive for each required scope.
