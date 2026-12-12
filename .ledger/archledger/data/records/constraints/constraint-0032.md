---
schema_version: 4
id: constraint-0032
kind: constraint
type: constraint
title: The current working directory selects the project root
status: accepted
section: architecture_constraints
order: 40
version: 6
category: technical
impact:
  Users and automation must invoke commands from the intended repository root;
  paths outside it are rejected.
body_format: markdown
source_refs:
  - path: contractledger/cli.py
    role: implements
    reason: Resolves the project root from Path.cwd.
---

The CLI treats the current working directory as the project root. It does not search parent directories or accept a separate root option in v0.1.
