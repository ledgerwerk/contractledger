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
version: 11
environment: local development and CI
maps_building_blocks:
  - block-0050
  - block-0052
  - block-0055
body_format: markdown
source_refs:
  - path: pyproject.toml
    role: implements
    reason:
      Defines Python support, conditional TOML parsing dependency, wheel and sdist
      packaging, console entry point, and optional extras.
  - path: .github/workflows/tests.yml
    role: validates
    reason: Runs supported Python CI lanes and local repository gates.
  - path: .github/workflows/codecov.yml
    role: validates
    reason: Configures test coverage reporting in CI.
  - path: .github/workflows/pre-commit.yml
    role: validates
    reason: Runs repository pre-commit checks in CI.
  - path: .github/workflows/python-publish.yml
    role: implements
    reason: Defines package publication workflow boundaries.
  - path: .pre-commit-config.yaml
    role: implements
    reason: Defines local source-quality and repository validation hooks.
  - path: .ruff.toml
    role: implements
    reason: Configures Python linting and formatting policy.
  - path: .ledger/contractledger/config.toml
    role: documents
    reason: Stores repository-specific configuration for local execution.
  - path: docs/release.md
    role: documents
    reason: Describes local release readiness and maintainer-only publication boundaries.
links:
  - rel: relates_to
    target: block-0050
    reason: The package is deployed into the local repository and CI environment.
---

## Environment

ContractLedger is distributed as a Python wheel and source distribution for Python 3.10 and newer. Python 3.10 installs the conditional `tomli` dependency; Python 3.11 and newer use `tomllib` from the standard library. Users can invoke the `contractledger` console entry point or `python -m contractledger` from a local repository checkout.

## Repository state

The checkout contains Python source and the `.ledger/contractledger/` configuration and approved baseline. The current working directory selects the repository root. CI checks the same checkout and invokes the public CLI; optional verifier dependencies are installed only in jobs that select them.

## Operational boundary

This record describes local package and CI use. It does not imply a hosted documentation site or external publication.
