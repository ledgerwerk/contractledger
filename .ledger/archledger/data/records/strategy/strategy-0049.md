---
schema_version: 4
id: strategy-0049
kind: strategy
type: strategy_item
title: Keep symbolic and type verification external and optional
status: accepted
section: solution_strategy
order: 60
version: 6
drivers:
  - quality-0020
  - quality-0017
constraints:
  - constraint-0030
  - constraint-0035
related_adrs:
  - adr-0061
body_format: markdown
---

## Strategy

Declare CrossHair and BasedPyright in an optional verification extra and invoke their executables only when the user explicitly selects the corresponding command.

## Trade-offs

The core keeps zero mandatory runtime dependencies, while deeper checks require optional installation and an appropriate trust decision.
