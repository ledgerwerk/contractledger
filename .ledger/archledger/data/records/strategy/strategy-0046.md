---
schema_version: 4
id: strategy-0046
kind: strategy
type: strategy_item
title: Require explicit approval before replacing the baseline
status: accepted
section: solution_strategy
order: 30
version: 7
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

Treat baseline acceptance as an explicit command after full contract review; verification commands report drift and never update the baseline.

## Trade-offs

The approver must perform an additional review step, but accidental contract approval cannot be hidden inside a passing check.
