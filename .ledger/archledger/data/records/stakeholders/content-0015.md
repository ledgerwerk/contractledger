---
schema_version: 4
id: content-0015
kind: content
type: stakeholder
title: CI and release maintainer
status: accepted
section: introduction_and_goals
order: 30
version: 6
contact: Repository CI and release configuration
expectations:
  - Run the supported Python matrix and static checks
  - Gate on contract validation and approved baseline drift
  - Verify release artifacts and installed version behavior
body_format: markdown
source_refs:
  - path: docs/release.md
    role: documents
    reason: Documents the maintainer release gate.
---

CI and release maintainers need reproducible commands, reviewable artifacts, and an accurate indication of Python and optional-tool support.
