---
schema_version: 4
id: constraint-0029
kind: constraint
type: constraint
title: Python support starts at 3.10
status: accepted
section: architecture_constraints
order: 10
version: 11
category: technical
impact:
  Earlier interpreter versions are unsupported and must not be represented as
  passing CI lanes.
body_format: markdown
source_refs:
  - path: pyproject.toml
    role: implements
    reason:
      Declares Python >=3.10 and the conditional tomli dependency for versions
      below 3.11.
---

Python 3.10 is the minimum supported runtime. It uses the conditional `tomli` dependency because the standard library does not provide `tomllib` until Python 3.11. Source configuration, CI, packaging metadata, and syntax tooling must agree with this support boundary.
