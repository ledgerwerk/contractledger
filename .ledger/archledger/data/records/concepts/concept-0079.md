---
schema_version: 4
id: concept-0079
kind: concept
type: concept
title: Separate declaration checks from implementation verification
status: accepted
section: cross_cutting_concepts
order: 10
version: 12
applies_to:
  - contractledger/contracts.py
  - contractledger/checks.py
  - contractledger/baseline.py
  - contractledger/runners.py
body_format: markdown
source_refs:
  - path: docs/contracts.md
    role: documents
    reason: Explains declaration syntax and non-enforced effects.
  - path: docs/verification.md
    role: documents
    reason: Separates syntax checks from external symbolic and type analysis.
  - path: docs/security.md
    role: documents
    reason: Explains target-code trust for execution-based verification.
links:
  - rel: relates_to
    target: adr-0059
    reason: The concept includes non-importing AST discovery.
  - rel: relates_to
    target: adr-0060
    reason: The concept includes explicit baseline approval.
  - rel: relates_to
    target: adr-0061
    reason: The concept includes the external verifier boundary.
---

## Principle

ContractLedger distinguishes declaration inspection from evidence about implementation behavior. The native path parses docstring declarations and validates configured syntax without importing targets. It resolves static public exports, records callable signatures, and compares separately represented behavior clauses and effects metadata. Conservative AST checks can flag directly evidenced contradictions, but they do not provide complete effect inference or prove that code satisfies a declaration. Manual mode records a human-approved baseline; explicitly managed mode synchronizes generated state only after validation. Optional CrossHair and BasedPyright processes provide separate analyses, with symbolic execution retaining a target-code trust boundary.

## Applies to

Source discovery, public API and signature tracking, declaration validation, manual approval and managed baseline synchronization, machine output, and optional external verification.
