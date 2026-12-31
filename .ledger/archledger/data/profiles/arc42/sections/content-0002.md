---
schema_version: 4
id: content-0002
kind: content
type: section
section: architecture_constraints
title: Architecture Constraints
order: 20
status: accepted
version: 5
body_format: markdown
---

The package supports Python 3.11 or newer. It uses the standard-library `tomllib` to parse configuration, with no TOML compatibility dependency. CrossHair and BasedPyright are optional in the `verify` extra; Hypothesis is optional in the `verification` extra. Packaging uses setuptools and setuptools-scm. See `pyproject.toml`.
