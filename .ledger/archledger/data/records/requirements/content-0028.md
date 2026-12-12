---
schema_version: 4
id: content-0028
kind: content
type: requirement
title: Delegate optional symbolic and type analysis to external tools
status: accepted
section: introduction_and_goals
order: 60
version: 9
source: ContractLedger source behavior and release-readiness handoff
priority: should
stakeholders:
  - content-0013
  - content-0014
  - content-0015
quality_goals:
  - quality-0020
body_format: markdown
source_refs:
  - path: contractledger/runners.py
    role: implements
    reason: Invokes CrossHair and BasedPyright as external processes.
  - path: pyproject.toml
    role: implements
    reason: Declares external tools in the optional verify extra.
---

## Requirement

ContractLedger shall offer opt-in CrossHair symbolic analysis and BasedPyright type checking through external optional processes, without making either tool a mandatory runtime dependency.

## Rationale

The native core remains small and non-importing while deeper analysis retains a distinct execution and trust boundary.
