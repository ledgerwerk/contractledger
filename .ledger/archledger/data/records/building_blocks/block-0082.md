---
schema_version: 4
id: block-0082
kind: block
type: white_box
title: Incremental execution and runtime evidence
status: accepted
section: building_block_view
level: 1
parent: block-0050
order: 70
version: 3
diagram: null
quality_characteristics: []
tags: []
body_format: markdown
source_refs:
  - path: contractledger/testing.py
    role: implements
    reason: Builds pytest commands and runs optional incremental evidence collection.
  - path: contractledger/pytest_plugin.py
    role: implements
    reason: Captures pytest collection and test-phase outcomes for evidence manifests.
  - path: contractledger/evidence.py
    role: implements
    reason: Stores per-test coverage and freshness evidence in a disposable SQLite database.
  - path: contractledger/runtime.py
    role: implements
    reason: Runs isolated pytest-child audit observation and writes bounded reports.
  - path: contractledger/runtime_plugin.py
    role: implements
    reason: Associates observed audit events with active pytest node IDs.
  - path: contractledger/verification_cache.py
    role: implements
    reason: Caches only valid passing contract-verification reports by dependency fingerprint.
  - path: pyproject.toml
    role: implements
    reason: Declares testmon and pytest-cov in an optional incremental extra.
  - path: .gitignore
    role: implements
    reason: Excludes disposable test and verification evidence artifacts.
  - path: tests/test_testing.py
    role: validates
    reason: Covers pytest mode selection, fallback, and exit-code preservation.
  - path: tests/test_evidence.py
    role: validates
    reason: Covers evidence completeness, invalidation, and persistence.
  - path: tests/test_runtime.py
    role: validates
    reason: Covers child-process audit reporting, redaction, and completeness.
  - path: tests/test_verification_cache.py
    role: validates
    reason: Covers fingerprint invalidation and passing-only cache reuse.
  - path: docs/effect-aware-verification.md
    role: documents
    reason: Documents optional integrations, artifact locations, and trust limits.
---

## Motivation

Keep incremental execution explainable and disposable. Preserve the full pytest and contract-verification paths, and isolate irreversible Python audit hooks from the parent CLI process.

## Contained building blocks

- `contractledger.testing` runs pytest with full, learning, changed, and observed modes using the current interpreter.
- `contractledger.pytest_plugin` captures collection and test-phase outcomes; `contractledger.evidence` combines these manifests with optional Coverage.py contexts and stores versioned per-test mappings in SQLite.
- `contractledger.runtime` installs bounded audit observation in a dedicated pytest child; `contractledger.runtime_plugin` supplies active test context.
- `contractledger.verification_cache` fingerprints contract dependencies and reuses only valid passing per-symbol reports.

## Important interfaces

Testmon and pytest-cov are optional. Missing, stale, incomplete, or uncertain impact evidence causes full-suite fallback. Runtime reports retain effect categories and relative attribution without event arguments or resource contents; audit observation is not a security sandbox. Verification failures, timeouts, and unsupported results are never cached as passing evidence.
