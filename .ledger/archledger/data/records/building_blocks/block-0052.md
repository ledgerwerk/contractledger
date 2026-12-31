---
schema_version: 4
id: block-0052
kind: block
type: white_box
title: CLI orchestration and human dashboard
status: accepted
section: building_block_view
level: 2
parent: block-0050
order: 10
version: 21
diagram: diagram-0072
quality_characteristics:
  - separate machine and human output
  - deterministic command behavior
tags:
  - cli
  - presentation
body_format: markdown
source_refs:
  - path: contractledger/cli.py
    role: implements
    reason: Coordinates CLI commands and output.
  - path: contractledger/model.py
    role: implements
    reason: Defines structured result and finding models.
  - path: contractledger/view.py
    role: implements
    reason: Renders human-readable dashboard output.
  - path: tests/test_cli.py
    role: validates
    reason: Covers command parsing, output, and exit status.
  - path: docs/cli.md
    role: documents
    reason: Documents public commands and compatibility behavior.
  - path: docs/effect-aware-verification.md
    role: documents
    reason: Explains effect, impact, runtime, and cache commands.
links:
  - rel: implements
    target: block-0051
    reason: The CLI component provides the public command-line interface.
  - rel: implements
    target: content-0026
    reason: Structured CLI results and exit behavior implement this requirement.
  - rel: implements
    target: content-0027
    reason: The separate dashboard implements this requirement.
---

## Motivation

Place command dispatch and presentation at the application boundary so native analysis, baseline handling, incremental planning, and optional subprocesses share predictable CLI behavior.

## Contained building blocks

- `contractledger.cli` parses commands, resolves the working-directory project root, and coordinates analysis, baseline, test, and verification operations.
- `contractledger.model` carries structured findings, export identities, signatures, declaration categories, and scan results.
- `contractledger.view` renders the human dashboard separately from JSON and includes effect inventory and evidence freshness summaries.

## Important interfaces

The CLI offers scan summaries, symbol details, public and declaration-focused filters, focused export and signature inspection, non-executing verifier preflight, effects inventory/check/graph/runtime commands, conservative impact planning, and full/learn/changed pytest modes. Machine clients consume versioned structured output and exit status rather than dashboard text. Existing checks and baseline behavior remain separate from best-effort effect reports. Incremental and runtime commands preserve pytest status and explain fallback or incomplete evidence. Pure-only verification remains opt-in; its metadata is not a safety guarantee.
