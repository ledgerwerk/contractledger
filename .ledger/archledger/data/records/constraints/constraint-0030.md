---
schema_version: 4
id: constraint-0030
kind: constraint
type: constraint
title: Mandatory runtime dependencies remain standard-library only
status: accepted
section: architecture_constraints
order: 20
version: 6
category: technical
impact:
  Adding a mandatory dependency would change installation cost, runtime surface,
  and the zero-dependency release promise.
body_format: markdown
source_refs:
  - path: pyproject.toml
    role: implements
    reason: Keeps project.dependencies empty and separates optional groups.
---

The native package must have no mandatory third-party runtime dependencies. Optional verifier and development tools remain separate dependency groups.
