---
schema_version: 4
id: constraint-0034
kind: constraint
type: constraint
title: Distribute the package as a standard wheel and source distribution
status: accepted
section: architecture_constraints
order: 60
version: 8
category: technical
impact:
  Release automation and installed-package behavior must be verified against
  built artifacts, not only the source checkout.
body_format: markdown
source_refs:
  - path: pyproject.toml
    reason: Configures setuptools packaging and dynamic setuptools-scm versioning.
    role: implements
  - path: MANIFEST.in
    reason: Prunes `.ledger` and generated backup state from source distributions.
    role: implements
  - path: tests/test_packaging.py
    reason: Checks package contents, metadata, and installed CLI behavior.
    role: validates
  - path: tools/check_release_artifacts.py
    reason: Checks artifact names and metadata against the actual release tag.
    role: implements
  - path: tests/test_release_artifacts.py
    reason: Tests matching and mismatched artifact versions and archive exclusions.
    role: validates
  - path: .github/workflows/python-publish.yml
    reason: Runs artifact checks before upload to the package registry.
    role: implements
  - path: docs/release.md
    reason: Documents exact-tag artifact verification before publication.
    role: documents
---

ContractLedger is distributed through standard Python wheel and source distribution artifacts, with setuptools and setuptools-scm providing build metadata.
