---
schema_version: 4
id: constraint-0035
kind: constraint
type: constraint
title: Verification and type-checking tools remain external and optional
status: accepted
section: architecture_constraints
order: 70
version: 12
category: technical
impact:
  Their output, execution behavior, and environment requirements remain outside
  native discovery and require an explicit trust decision. Worker processes do not
  sandbox target or strategy code.
body_format: markdown
source_refs:
  - path: contractledger/runners.py
    role: implements
    reason: Locates and invokes external verifier executables.
  - path: pyproject.toml
    role: implements
    reason: Declares verifier packages in the optional extra.
  - path: contractledger/hypothesis_backend.py
    role: implements
    reason: Runs Hypothesis as an optional external worker backend.
  - path: contractledger/hypothesis_worker.py
    role: implements
    reason: Executes concrete verification outside the native command process.
---

CrossHair and Hypothesis verification, and BasedPyright type checking, remain optional tools invoked through explicit commands and external worker processes rather than the native mandatory runtime.
