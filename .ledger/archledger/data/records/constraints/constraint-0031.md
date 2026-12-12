---
schema_version: 4
id: constraint-0031
kind: constraint
type: constraint
title: Native discovery must not import target modules
status: accepted
section: architecture_constraints
order: 30
version: 6
category: technical
impact:
  Importing targets could execute side effects and make discovery depend on
  runtime dependencies.
body_format: markdown
source_refs:
  - path: contractledger/contracts.py
    role: implements
    reason: Discovers symbols by parsing source with ast.parse.
---

Native scan and check operate on Python source with AST parsing and do not import target modules. Optional external analysis is a separate operation.
