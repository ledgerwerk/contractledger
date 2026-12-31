---
schema_version: 4
id: quality-0020
kind: quality
type: quality_goal
title: Minimal runtime dependency footprint
status: accepted
section: introduction_and_goals
order: 40
version: 15
priority: 1
scenario:
  Python 3.11 and newer use standard-library tomllib without a runtime compatibility
  dependency; CrossHair and BasedPyright are installed only through the optional verify
  extra; Hypothesis is installed through the optional verification extra.
body_format: markdown
source_refs:
  - path: pyproject.toml
    reason:
      Declares no runtime dependency and keeps verification tools in optional
      extras.
    role: implements
  - path: contractledger/config.py
    reason: Uses standard-library tomllib for configuration parsing.
    role: implements
  - path: tests/test_config.py
    reason: Covers standard-library configuration parsing.
    role: validates
  - path: tests/test_packaging.py
    reason: Checks wheel metadata for Python >=3.11 and absence of a tomli requirement.
    role: validates
---

The native scanner, validator, baseline mechanism, JSON interface, and dashboard keep the runtime dependency footprint minimal. Python 3.11 and newer use standard-library `tomllib` for configuration parsing, with no TOML compatibility dependency. CrossHair and BasedPyright remain optional in the `verify` extra; Hypothesis is optional in the `verification` extra.
