---
schema_version: 4
id: content-0028
kind: content
type: requirement
title: Offer opt-in verification and type analysis through optional tools
status: accepted
section: introduction_and_goals
order: 60
version: 15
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
  - path: contractledger/verification.py
    role: implements
    reason: Produces condition-level evidence and enforces the selected assurance policy.
  - path: contractledger/hypothesis_backend.py
    role: implements
    reason: Provides optional Hypothesis backend selection and execution.
  - path: contractledger/hypothesis_worker.py
    role: implements
    reason: Executes concrete property tests and evaluates conditions.
  - path: tests/test_verification.py
    role: validates
    reason: Validates the required backend and evidence semantics.
---

## Requirement

ContractLedger shall offer opt-in CrossHair symbolic analysis and Hypothesis concrete property testing through optional external workers, plus BasedPyright type checking through an optional process. No tool becomes a mandatory native runtime dependency. Structured verification must report condition-level evidence and must distinguish concrete `tested` outcomes from symbolic `confirmed` outcomes.

## Rationale

The native core remains small and non-importing while deeper analysis retains a distinct execution and trust boundary. Explicit backend and policy selection preserves existing CrossHair behavior and prevents fallback testing from being presented as symbolic confirmation.
