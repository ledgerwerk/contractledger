---
schema_version: 4
id: quality-0020
kind: quality
type: quality_goal
title: Zero mandatory runtime dependencies
status: accepted
section: introduction_and_goals
order: 40
version: 6
priority: 1
scenario:
  The project declares no mandatory runtime dependencies; CrossHair and BasedPyright
  are installed only through the verify extra.
body_format: markdown
source_refs:
  - path: pyproject.toml
    role: implements
    reason: Declares an empty mandatory dependency list and optional tool groups.
---

The native scanner, validator, baseline mechanism, JSON interface, and dashboard use the Python standard library only. Optional analysis tools remain separate extras.
