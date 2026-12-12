---
schema_version: 4
id: constraint-0035
kind: constraint
type: constraint
title: CrossHair and BasedPyright remain external optional processes
status: accepted
section: architecture_constraints
order: 70
version: 7
category: technical
impact:
  Their output, execution behavior, and environment requirements remain outside
  native discovery and require an explicit trust decision.
body_format: markdown
source_refs:
  - path: contractledger/runners.py
    role: implements
    reason: Locates and invokes external verifier executables.
  - path: pyproject.toml
    role: implements
    reason: Declares verifier packages in the optional extra.
---

CrossHair and BasedPyright are invoked as external optional tools and are not part of the native mandatory runtime.
