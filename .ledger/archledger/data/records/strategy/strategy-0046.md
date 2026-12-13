---
schema_version: 4
id: strategy-0046
kind: strategy
type: strategy_item
title: Use explicit baseline policy with managed synchronization
status: accepted
section: solution_strategy
order: 30
version: 9
drivers:
  - quality-0019
constraints:
  - constraint-0036
related_adrs:
  - adr-0060
body_format: markdown
source_refs:
  - path: contractledger/baseline.py
    role: implements
    reason: Writes the baseline only through explicit acceptance.
---

## Strategy

Make baseline behavior an explicit repository policy. Manual mode remains the default and requires reviewed `baseline accept`. In opted-in managed mode, `baseline sync` is the explicit command that validates source and contracts before atomically updating the generated snapshot. Scan, check, and diff never write the baseline.

## Trade-offs

Manual mode retains its human review boundary. Managed mode avoids duplicating approval where another workflow already governs behavior changes, while preserving drift detection and fail-closed validation.
