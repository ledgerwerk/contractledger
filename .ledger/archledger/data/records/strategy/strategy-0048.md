---
schema_version: 4
id: strategy-0048
kind: strategy
type: strategy_item
title: Separate machine JSON from the human dashboard
status: accepted
section: solution_strategy
order: 50
version: 9
drivers:
  - quality-0018
  - quality-0022
constraints:
  - constraint-0083
related_adrs:
  - adr-0080
body_format: markdown
source_refs:
  - path: contractledger/cli.py
    role: implements
    reason: Produces JSON and routes view separately.
  - path: contractledger/view.py
    role: implements
    reason: Renders human-readable dashboard output.
---

## Strategy

Emit JSON from structured CLI commands and render a separate terminal dashboard for people.

## Trade-offs

The dashboard can evolve as presentation without becoming a machine compatibility surface; agents must use JSON rather than parse terminal formatting.
