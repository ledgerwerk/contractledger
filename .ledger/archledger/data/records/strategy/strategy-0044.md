---
schema_version: 4
id: strategy-0044
kind: strategy
type: strategy_item
title: Use AST discovery instead of importing target modules
status: accepted
section: solution_strategy
order: 10
version: 7
drivers:
  - quality-0017
  - quality-0020
constraints:
  - constraint-0031
  - constraint-0033
related_adrs:
  - adr-0059
body_format: markdown
source_refs:
  - path: contractledger/contracts.py
    role: implements
    reason: Uses ast.parse and AST visitors for declaration discovery.
---

## Strategy

Read source as UTF-8 and parse it with Python's AST to discover declaration structure without importing inspected modules.

## Trade-offs

This keeps native discovery predictable and avoids target import side effects, but provides syntactic declaration facts rather than semantic proof.
