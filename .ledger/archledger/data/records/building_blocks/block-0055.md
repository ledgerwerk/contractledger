---
schema_version: 4
id: block-0055
kind: block
type: white_box
title: Optional verification runners
status: accepted
section: building_block_view
level: 2
parent: block-0050
order: 40
version: 19
diagram: null
quality_characteristics:
  - minimal compatibility dependency footprint
  - explicit external execution boundary
tags:
  - optional-tools
  - subprocess
body_format: markdown
source_refs:
  - path: contractledger/runners.py
    role: implements
    reason: Invokes CrossHair and BasedPyright as external processes.
  - path: pyproject.toml
    role: implements
    reason: Declares verifier packages in the optional verification extra.
  - path: tests/test_cli.py
    role: validates
    reason: Covers verifier command and missing-tool behavior.
  - path: contractledger/verification.py
    role: implements
    reason:
      Inventories conditions and applies backend selection, policies, and evidence
      aggregation.
  - path: contractledger/hypothesis_backend.py
    role: implements
    reason: Runs the optional concrete property-testing backend in an isolated worker.
  - path: contractledger/hypothesis_worker.py
    role: implements
    reason: Constructs valid candidates and evaluates concrete contract conditions.
  - path: tests/test_verification.py
    role: validates
    reason:
      Covers condition-level reports, backend isolation, Hypothesis semantics,
      and policy results.
  - path: contractledger/skills/contractledger/SKILL.md
    role: documents
    reason: Packages agent verification guidance with the optional verification runners.
  - path: contractledger/skills/contractledger/references/pydantic-verification.md
    role: documents
    reason:
      Packages Pydantic verification recovery guidance with the optional verification
      runners.
links:
  - rel: implements
    target: content-0028
    reason: External optional verifier execution implements this requirement.
---

## Motivation

Offer deeper symbolic, concrete, and type analysis without expanding the native runtime or importing verifier libraries into ContractLedger's CLI process.

## Contained building blocks

`contractledger.verification` inventories conditions, selects backends, applies assurance policy, and aggregates condition-level evidence. `contractledger.runners` launches CrossHair target workers, while `contractledger.hypothesis_backend` launches `contractledger.hypothesis_worker`. BasedPyright, CrossHair, and Hypothesis remain optional dependencies. Their behavior is selected explicitly through `verify` or `typecheck` commands.

## Important interfaces

The legacy `verify PATH` invocation preserves direct CrossHair delegation. Structured verification emits schema-versioned target and condition records, including independent backend attempts, source locations, diagnostics, example counts, time budgets, and coverage gaps. CrossHair's `--timeout` remains per condition; `--total-timeout` bounds the complete structured run. `strict-symbolic` requires CrossHair confirmation, while `tested` accepts sufficient concrete Hypothesis examples without calling them proof.

Execution workers isolate verifier failures and support bounded runs. They execute target and strategy code and are not security sandboxes.
