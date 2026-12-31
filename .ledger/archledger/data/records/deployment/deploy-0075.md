---
schema_version: 4
id: deploy-0075
kind: deploy
type: infrastructure
title: Local package, repository state, and CI deployment
status: accepted
section: deployment_view
level: 1
parent: null
order: 10
version: 13
environment: local development and CI
maps_building_blocks:
  - block-0050
  - block-0052
  - block-0055
body_format: markdown
source_refs:
  - path: pyproject.toml
    reason:
      Defines Python 3.11+ support, TOML parsing, wheel and sdist packaging, the
      console entry point, and optional extras.
    role: implements
  - path: .github/workflows/tests.yml
    reason: Runs supported Python CI lanes and repository verification gates.
    role: validates
  - path: .github/workflows/codecov.yml
    reason: Configures test coverage reporting in CI.
    role: validates
  - path: .github/workflows/pre-commit.yml
    reason: Runs repository pre-commit checks in CI.
    role: validates
  - path: .github/workflows/python-publish.yml
    reason:
      Checks out the exact published tag and validates artifact versions and contents
      before upload.
    role: implements
  - path: .pre-commit-config.yaml
    reason: Defines local source-quality and repository validation hooks.
    role: implements
  - path: .ruff.toml
    reason: Configures Python linting and formatting policy.
    role: implements
  - path: .ledger/contractledger/config.toml
    reason: Stores repository-specific configuration for local execution.
    role: documents
  - path: docs/release.md
    reason: Describes version-independent release readiness and real-tag artifact gates.
    role: documents
  - path: MANIFEST.in
    reason: Excludes ledger internals and backup state from source distributions.
    role: implements
  - path: tools/check_release_artifacts.py
    reason:
      Validates release artifact filenames, metadata, and archive contents against
      the tag.
    role: implements
  - path: tests/test_packaging.py
    reason: Checks built artifact contents and installed CLI behavior outside the checkout.
    role: validates
  - path: tests/test_release_artifacts.py
    reason: Exercises matching and mismatched release artifacts offline.
    role: validates
  - path: tests/test_precommit_formatting.py
    reason: Covers formatting policy enforcement in the local pre-commit workflow.
    role: validates
links:
  - rel: relates_to
    target: block-0050
    reason: The package is deployed into the local repository and CI environment.
---

## Environment

ContractLedger is distributed as a Python wheel and source distribution for Python 3.11 and newer. Configuration parsing uses the standard-library `tomllib` without a compatibility dependency. Users can invoke the `contractledger` console entry point or `python -m contractledger` from a local repository checkout.

## Repository state

The checkout contains Python source and the `.ledger/contractledger/` configuration and approved baseline. The current working directory selects the repository root. CI tests Python 3.11 and newer supported lanes and invokes the public CLI; optional verifier dependencies are installed only in jobs that select them. The publishing workflow checks out the exact release tag and verifies artifact versions and contents before upload.

## Operational boundary

This record describes local package and CI use. It does not imply a hosted documentation site or external publication.
