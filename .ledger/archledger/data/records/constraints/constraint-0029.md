---
schema_version: 4
id: constraint-0029
kind: constraint
type: constraint
title: Python support starts at 3.11
status: accepted
section: architecture_constraints
order: 10
version: 14
category: technical
impact:
  Earlier interpreter versions are unsupported and must not be represented as
  passing CI lanes.
body_format: markdown
source_refs:
  - path: pyproject.toml
    reason: Declares Python >=3.11 and aligned package and tool support metadata.
    role: implements
  - path: contractledger/config.py
    reason: Loads project TOML through the standard-library tomllib module.
    role: implements
  - path: tests/test_config.py
    reason: Covers TOML configuration loading under the supported Python floor.
    role: validates
  - path: .github/workflows/tests.yml
    reason: Runs Python 3.11 and newer supported test lanes.
    role: validates
  - path: .ruff.toml
    reason: Sets Ruff's target syntax version to the supported floor.
    role: implements
  - path: .pre-commit-config.yaml
    reason: Sets syntax and compatibility checks to Python 3.11.
    role: implements
  - path: README.md
    reason: Documents Python 3.11 as the minimum supported runtime.
    role: documents
  - path: docs/getting-started.md
    reason: Documents the Python 3.11 installation requirement.
    role: documents
---

Python 3.11 is the minimum supported runtime. Configuration parsing uses the standard-library `tomllib`. Runtime metadata, CI, packaging, and syntax tooling must agree with this support boundary; Python versions before 3.11 are not supported.
