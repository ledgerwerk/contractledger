---
schema_version: 4
id: block-0053
kind: block
type: white_box
title: Source discovery and declaration checks
status: accepted
section: building_block_view
level: 2
parent: block-0050
order: 20
version: 17
diagram: diagram-0073
quality_characteristics:
  - no target imports during native discovery
  - fail-closed source inspection
tags:
  - ast
  - source-analysis
body_format: markdown
source_refs:
  - path: contractledger/contracts.py
    role: implements
    reason: Reads source with UTF-8 decoding and discovers declarations with the AST.
  - path: contractledger/exports.py
    role: implements
    reason: Resolves static public exports and import aliases without importing modules.
  - path: contractledger/signatures.py
    role: implements
    reason: Creates canonical callable signatures from AST declarations.
  - path: contractledger/effects.py
    role: implements
    reason: Validates effects and collects conservative purity facts.
  - path: contractledger/scan_cache.py
    role: implements
    reason: Caches checksummed per-file scan data with configuration and parser keys.
  - path: contractledger/checks.py
    role: implements
    reason: Validates declaration syntax and configured public-contract requirements.
  - path: contractledger/model.py
    role: implements
    reason: Carries export, signature, behavior, effect, purity, and finding data.
  - path: tests/test_contracts.py
    role: validates
    reason: Covers source parsing and contract discovery behavior.
  - path: tests/test_exports.py
    role: validates
    reason: Covers public export resolution and findings.
  - path: tests/test_signatures.py
    role: validates
    reason: Covers canonical signature extraction.
  - path: tests/test_effects.py
    role: validates
    reason: Covers effect vocabulary and metadata validation.
  - path: tests/test_purity.py
    role: validates
    reason: Covers directly evidenced AST purity findings.
  - path: tests/test_scan_cache.py
    role: validates
    reason: Covers cache invalidation, pruning, and corruption recovery.
links:
  - rel: implements
    target: content-0023
    reason: Source discovery and declaration checks implement this requirement.
  - rel: implements
    target: content-0024
    reason: Source discovery and declaration checks implement this requirement.
---

## Motivation

Discover public contract structure and validate configured declaration syntax without importing inspected modules.

## Contained building blocks

- `contractledger.contracts` reads Python source as UTF-8 and parses its abstract syntax tree to discover declarations.
- `contractledger.exports` resolves static `__all__` declarations and import aliases, including export origin identities and unresolved or cyclic targets.
- `contractledger.signatures` creates canonical callable signatures from syntax trees.
- `contractledger.effects` validates effect names and collects conservative purity facts, such as direct self mutation or global writes.
- `contractledger.checks` validates behavior clauses, effects metadata, and configured public-contract requirements.
- `contractledger.scan_cache` stores disposable checksummed per-file scan results keyed by source and analysis configuration.

## Important interfaces

Produces structured contract data and findings for the CLI and baseline comparison. Behavior clauses, effect declarations, signatures, and public exports remain separate contract properties. Syntax, decoding, export-resolution, and cache-integrity failures remain visible or recover by rescanning as appropriate. Native discovery never imports target modules.
