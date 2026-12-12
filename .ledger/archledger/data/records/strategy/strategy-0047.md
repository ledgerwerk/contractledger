---
schema_version: 4
id: strategy-0047
kind: strategy
type: strategy_item
title: Compare the repository-wide baseline even for targeted checks
status: accepted
section: solution_strategy
order: 40
version: 7
drivers:
  - quality-0019
  - quality-0022
constraints:
  - constraint-0032
related_adrs:
  - adr-0060
body_format: markdown
source_refs:
  - path: contractledger/cli.py
    role: implements
    reason: Scans the full repository for baseline comparison on targeted checks.
---

## Strategy

Validate the requested path and compare the baseline against the complete repository contract set, so unrelated drift cannot be masked by a narrow target.

## Trade-offs

A targeted check may fail because another file changed an approved contract, which requires repository-level investigation.
