---
schema_version: 4
id: content-0008
kind: content
type: section
section: cross_cutting_concepts
title: Cross-cutting Concepts
order: 80
status: accepted
version: 3
body_format: markdown
---

ContractLedger tracks public exports, canonical callable signatures, behavior clauses, and effects metadata as separate parts of the declared contract surface. Conservative AST checks may report directly evidenced purity contradictions but do not perform complete effect inference or enforce runtime behavior. JSON output and exit codes support automation. Source scanning fails closed when targets cannot be inspected or parsed. See `README.md`.
