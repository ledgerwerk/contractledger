---
schema_version: 4
id: strategy-0049
kind: strategy
type: strategy_item
title: Keep symbolic and type verification external and optional
status: accepted
section: solution_strategy
order: 60
version: 9
drivers:
  - quality-0020
  - quality-0017
constraints:
  - constraint-0030
  - constraint-0035
related_adrs:
  - adr-0061
body_format: markdown
source_refs:
  - path: pyproject.toml
    reason: Keeps CrossHair, Hypothesis, and BasedPyright in optional dependency groups.
    role: implements
  - path: contractledger/config.py
    reason: Uses the standard-library TOML parser on the supported Python 3.11+ runtime.
    role: implements
  - path: contractledger/runners.py
    reason: Invokes optional verifier and type-checker executables explicitly.
    role: implements
  - path: tests/test_verification.py
    reason: Covers explicit verifier selection and assurance behavior.
    role: validates
---

## Strategy

Declare CrossHair and BasedPyright in an optional verification extra and invoke their executables only when the user explicitly selects the corresponding command. Keep Hypothesis in its own optional verification extra.

## Trade-offs

The native runtime remains small. Python 3.11 and newer provide standard-library `tomllib`, so no compatibility parser dependency is needed. Deeper verification requires optional installation and an appropriate trust decision.
