---
schema_version: 4
id: quality-0020
kind: quality
type: quality_goal
title: Minimal runtime dependency footprint
status: accepted
section: introduction_and_goals
order: 40
version: 12
priority: 1
scenario:
  Python 3.10 installs conditional tomli support for TOML parsing; Python
  3.11 and newer use tomllib. CrossHair and BasedPyright are installed only through
  the optional verify extra; Hypothesis is installed through the optional verification
  extra.
body_format: markdown
source_refs:
  - path: pyproject.toml
    role: implements
    reason:
      Declares conditional tomli for Python 3.10 and optional verifier and development
      dependencies.
---

The native scanner, validator, baseline mechanism, JSON interface, and dashboard keep the runtime dependency footprint minimal. Python 3.10 uses conditional `tomli` for TOML parsing, while Python 3.11 and newer use `tomllib`. CrossHair and BasedPyright remain optional in the `verify` extra; Hypothesis is optional in the `verification` extra.
