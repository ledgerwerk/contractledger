---
title: "Architecture Documentation"
version: 2
generator: "archledger 0.4.1.dev1+g67b8cac44.d19800101"
arc42_template_version: "9.0-EN"
---

# Architecture Documentation

Generated from archledger records. Do not edit this generated file directly.

# Introduction and Goals

ContractLedger provides a verification and approval surface for Python docstring contracts for developers, coding agents and CI. It discovers contracts without importing target modules, validates declarations, and detects changes against an explicitly approved repository baseline. Optional tools provide symbolic and type analysis. See `README.md`.

## Requirements Overview

<!-- archledger: no accepted records for this section yet -->

## Quality Goals

<!-- archledger: no accepted records for this section yet -->

## Stakeholders

<!-- archledger: no accepted records for this section yet -->

# Architecture Constraints

The package requires Python 3.12 or newer and has no mandatory runtime dependencies. CrossHair and BasedPyright are optional verification dependencies. Packaging uses setuptools and setuptools-scm. See `pyproject.toml`.

<!-- archledger: no accepted records for this section yet -->

# Context and Scope

Users invoke the CLI from a repository root. ContractLedger reads Python source and repository configuration, optionally reads or writes a local approved baseline, and emits human-readable or structured JSON output. It delegates optional checks to external CrossHair and BasedPyright processes. See `contractledger/cli.py` and `contractledger/runners.py`.

## Business Context

<!-- archledger: no accepted records for this section yet -->

## Technical Context

<!-- archledger: no accepted records for this section yet -->

# Solution Strategy

Discovery uses Python AST parsing rather than importing inspected modules. Validation checks contract declarations and configured public API requirements. An explicit approval step records the repository-wide contract payload, and subsequent checks report drift. Symbolic and type analysis remain separate opt-in operations. See `README.md`.

## Strategy Items

<!-- archledger: no accepted records for this section yet -->

# Building Block View

- `contractledger/cli.py` orchestrates commands and output.
- `contractledger/contracts.py` discovers symbols and parses contracts.
- `contractledger/checks.py` validates discovered declarations.
- `contractledger/model.py` defines shared result models.
- `contractledger/config.py` loads repository configuration.
- `contractledger/baseline.py` stores and compares approved contracts.
- `contractledger/runners.py` invokes optional verification tools.
- `contractledger/view.py` renders the terminal dashboard.

<!-- archledger: no accepted records for this section yet -->

# Runtime View

A check loads configuration and scans the requested target. For a targeted check it also scans the repository to compare the complete approved baseline. It validates target symbols and reports source, contract and baseline findings. Baseline acceptance is a separate explicit approval action. See `contractledger/cli.py` and `README.md`.

<!-- archledger: no accepted records for this section yet -->

# Deployment View

ContractLedger is distributed as a Python package with a `contractledger` console entry point and can also run as `python -m contractledger`. Repository configuration and baseline data reside under `.ledger/contractledger/`. CI can invoke the same CLI against a checkout. See `pyproject.toml` and `README.md`.

<!-- archledger: no accepted records for this section yet -->

# Cross-cutting Concepts

Contracts use PEP 316-style preconditions, postconditions, exception declarations and class invariants. Effects are declared metadata, not inferred or enforced behavior. JSON output and exit codes support automation. Source scanning fails closed when targets cannot be inspected or parsed. See `README.md`.

<!-- archledger: no accepted records for this section yet -->

# Architecture Decisions

The implementation separates non-importing discovery from optional execution-based analysis. Baseline approval is explicit and repository-wide, including for path-scoped checks. These are documented implementation choices, not independently recorded decision histories. See `README.md`.

<!-- archledger: no accepted records for this section yet -->

# Quality Requirements

The project emphasizes machine-readable findings, typed interfaces and repeatable verification. Repository checks include pytest, Ruff, strict BasedPyright, self-scan and baseline comparison, and release artifact validation. See `README.md` and `pyproject.toml`.

## Quality Requirements Overview

<!-- archledger: no accepted records for this section yet -->

## Quality Scenarios

<!-- archledger: no accepted records for this section yet -->

# Risks and Technical Debt

Contract syntax validation and baseline stability do not establish implementation correctness. Effects are not inferred or enforced. CrossHair executes analyzed code and requires trusted targets or an external sandbox; absence of a counterexample is not proof. See `README.md`.

## Risk Overview

<!-- archledger: no accepted records for this section yet -->

# Glossary

- **Contract**: docstring declarations such as preconditions, postconditions and invariants.
- **Effects**: declared metadata describing intended effects, without enforcement.
- **Baseline**: explicitly approved repository-wide contract payload used for drift detection.
- **Drift**: an added, changed or removed approved contract relative to the baseline.

See `README.md`.

<!-- archledger: no accepted records for this section yet -->
