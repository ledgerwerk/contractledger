---
schema_version: 4
id: content-0002
kind: content
type: section
section: architecture_constraints
title: Architecture Constraints
order: 20
status: accepted
version: 3
body_format: markdown
---

The package supports Python 3.10 or newer. Python 3.10 uses the conditional `tomli` runtime dependency to parse configuration; Python 3.11 and newer use the standard-library `tomllib`. CrossHair and BasedPyright are optional verification dependencies. Packaging uses setuptools and setuptools-scm. See `pyproject.toml`.
