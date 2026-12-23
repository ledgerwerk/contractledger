---
schema_version: 4
id: strategy-0045
kind: strategy
type: strategy_item
title: Separate declaration validation from execution-based verification
status: accepted
section: solution_strategy
order: 20
version: 9
drivers:
  - quality-0020
  - quality-0017
constraints:
  - constraint-0031
  - constraint-0035
related_adrs:
  - adr-0059
  - adr-0061
body_format: markdown
source_refs:
  - path: contractledger/checks.py
    role: implements
    reason: Validates declarations without executing targets.
  - path: contractledger/runners.py
    role: implements
    reason: Runs optional external verifiers.
---

## Strategy

Keep AST discovery, declaration validation, and baseline comparison in the native path. Preserve the legacy direct CrossHair behavior. Run CrossHair symbolic analysis and Hypothesis concrete property testing through explicit optional verification commands, and BasedPyright through the explicit type-check command. Structured verification reports each backend attempt per condition and never treats concrete examples as symbolic confirmation.

## Trade-offs

The split preserves a small non-executing core but leaves deeper analysis dependent on separate optional tools and their trust boundaries. Worker isolation limits failure propagation but is not a security sandbox.
