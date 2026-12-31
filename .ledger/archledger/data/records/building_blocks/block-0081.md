---
schema_version: 4
id: block-0081
kind: block
type: white_box
title: Shared source, effect, and impact analysis
status: accepted
section: building_block_view
level: 1
parent: block-0050
order: 60
version: 5
diagram: null
quality_characteristics: []
tags: []
body_format: markdown
source_refs:
  - path: contractledger/analysis.py
    role: implements
    reason: Builds the shared import-free symbol and dependency graph and maps Git changes.
  - path: contractledger/effect_analysis.py
    role: implements
    reason: Propagates versioned effects and reports witnesses and unresolved behavior.
  - path: contractledger/impact.py
    role: implements
    reason: Plans conservative test impact from changes and stored evidence.
  - path: tests/test_analysis.py
    role: validates
    reason: Covers deterministic graph extraction and Git change mapping.
  - path: tests/test_effect_analysis.py
    role: validates
    reason: Covers effect propagation, witnesses, policies, and unresolved sites.
  - path: tests/test_impact.py
    role: validates
    reason: Covers impact selection and conservative full-run fallback.
  - path: examples/effect_aware/app.py
    role: documents
    reason: Provides a small annotated source example with transitive filesystem effects.
  - path: examples/effect_aware/tests/test_app.py
    role: validates
    reason: Exercises the example effect-bearing functions with a temporary file.
  - path: docs/effect-aware-verification.md
    role: documents
    reason: Documents effect and impact semantics and limitations.
---

## Motivation

Share one deterministic, import-free AST graph between effect analysis, Git change mapping, and test-impact planning. Keep unknown behavior explicit so static effect inventory and test selection can explain their limits.

## Contained building blocks

- `contractledger.analysis` extracts symbol identities, source spans, dependency edges, fingerprints, reverse closures, and old/new Git changes.
- `contractledger.effect_analysis` propagates versioned effect rules through the shared graph and emits deterministic witnesses and policy findings.
- `contractledger.impact` combines changed symbols, graph closure, and stored test evidence to select tests or require a full run.

## Important interfaces

Analysis reads source without importing target modules and serializes relative paths with stable ordering. Effect reports separate declared, inferred, and unresolved behavior. Impact plans preserve pytest node IDs and expose evidence quality, unresolved edges, and fallback reasons. Heuristic resolution is not proof that an edge or effect set is complete.
