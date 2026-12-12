---
schema_version: 4
id: constraint-0029
kind: constraint
type: constraint
title: Python support starts at 3.12
status: accepted
section: architecture_constraints
order: 10
version: 6
category: technical
impact:
  Earlier interpreter versions are unsupported and must not be represented as
  passing CI lanes.
body_format: markdown
source_refs:
  - path: pyproject.toml
    role: implements
    reason: Declares requires-python >=3.12 and supported classifiers.
---

Python 3.12 is the minimum supported runtime. Source configuration, CI, and published metadata must agree with this support boundary.
