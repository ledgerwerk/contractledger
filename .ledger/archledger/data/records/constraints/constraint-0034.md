---
schema_version: 4
id: constraint-0034
kind: constraint
type: constraint
title: Distribute the package as a standard wheel and source distribution
status: accepted
section: architecture_constraints
order: 60
version: 7
category: technical
impact:
  Release automation and installed-package behavior must be verified against
  built artifacts, not only the source checkout.
body_format: markdown
source_refs:
  - path: pyproject.toml
    role: implements
    reason: Configures setuptools packaging and dynamic setuptools-scm versioning.
  - path: tests/test_packaging.py
    role: validates
    reason: Checks the contents and metadata of built distribution artifacts.
---

ContractLedger is distributed through standard Python wheel and source distribution artifacts, with setuptools and setuptools-scm providing build metadata.
