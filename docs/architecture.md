---
title: "Architecture Documentation"
version: 6
generator: "archledger 0.4.1.dev1+g67b8cac44.d19800101"
arc42_template_version: "9.0-EN"
---

# Architecture Documentation

Generated from archledger records. Do not edit this generated file directly.

# Introduction and Goals

ContractLedger provides a verification and approval surface for Python docstring contracts for developers, coding agents and CI. It discovers contracts without importing target modules, validates declarations, and detects changes against an explicitly approved repository baseline. Optional tools provide symbolic and type analysis. See `README.md`.

## Requirements Overview

| Title                                                            | Priority | Source                                                       | Stakeholders                             | Quality goals              |
| ---------------------------------------------------------------- | -------- | ------------------------------------------------------------ | ---------------------------------------- | -------------------------- |
| Discover declarations without importing targets                  | must     | ContractLedger source behavior and release-readiness handoff | content-0013, content-0014, content-0015 | quality-0017, quality-0020 |
| Validate declaration syntax and configured public contracts      | must     | ContractLedger source behavior and release-readiness handoff | content-0013, content-0016               | quality-0017               |
| Protect an explicitly approved repository-wide baseline          | must     | ContractLedger source behavior and release-readiness handoff | content-0013, content-0014, content-0016 | quality-0019               |
| Provide deterministic JSON and exit behavior for automation      | must     | ContractLedger source behavior and release-readiness handoff | content-0014, content-0015               | quality-0018               |
| Provide a human dashboard without mandatory runtime dependencies | should   | ContractLedger source behavior and release-readiness handoff | content-0013, content-0016               | quality-0020, quality-0022 |
| Delegate optional symbolic and type analysis to external tools   | should   | ContractLedger source behavior and release-readiness handoff | content-0013, content-0014, content-0015 | quality-0020               |

## Quality Goals

| Title                               | Priority | Scenario                                                                                                                                       |
| ----------------------------------- | -------- | ---------------------------------------------------------------------------------------------------------------------------------------------- |
| Fail-closed source inspection       | 1        | Given an outside-root, unreadable, invalid UTF-8, or syntactically invalid target, scan/check returns an error finding and a nonzero status.   |
| Deterministic machine output        | 1        | Repeated identical JSON commands emit schema_version 1 with sorted keys and the same success or failure exit class.                            |
| Explicit approval semantics         | 1        | Added, changed, or removed declarations make baseline diff non-clean; baseline acceptance refuses to write when validation errors are present. |
| Zero mandatory runtime dependencies | 1        | The project declares no mandatory runtime dependencies; CrossHair and BasedPyright are installed only through the verify extra.                |
| Typed package surface               | 1        | The built wheel contains contractledger/py.typed and basedpyright contractledger passes in the release-quality job.                            |
| Repository-scale simplicity         | 2        | A path-scoped check validates its target and still compares the complete repository contract set with the approved baseline.                   |

## Stakeholders

| Title                               | Contact                                            | Expectations                                                                                                                                                              |
| ----------------------------------- | -------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Python developer                    | ContractLedger developer and repository maintainer | Discover declarations without importing target modules, See actionable validation and baseline drift findings, Review the entire contract set before approval             |
| Coding agent                        | Agent harness operating in a source repository     | Consume versioned JSON and deterministic exit codes, Inspect target declarations before and after edits, Keep baseline acceptance as a human decision                     |
| CI and release maintainer           | Repository CI and release configuration            | Run the supported Python matrix and static checks, Gate on contract validation and approved baseline drift, Verify release artifacts and installed version behavior       |
| Contract approver and code reviewer | Repository code review process                     | Review the complete contract diff and its rationale, Distinguish declaration changes from implementation changes, Retain repository review as the baseline trust boundary |

# Architecture Constraints

The package requires Python 3.12 or newer and has no mandatory runtime dependencies. CrossHair and BasedPyright are optional verification dependencies. Packaging uses setuptools and setuptools-scm. See `pyproject.toml`.

- **Python support starts at 3.12**
  - Impact: Earlier interpreter versions are unsupported and must not be represented as passing CI lanes.
  - Notes: Python 3.12 is the minimum supported runtime. Source configuration, CI, and published metadata must agree with this support boundary.
- **Mandatory runtime dependencies remain standard-library only**
  - Impact: Adding a mandatory dependency would change installation cost, runtime surface, and the zero-dependency release promise.
  - Notes: The native package must have no mandatory third-party runtime dependencies. Optional verifier and development tools remain separate dependency groups.
- **Native discovery must not import target modules**
  - Impact: Importing targets could execute side effects and make discovery depend on runtime dependencies.
  - Notes: Native scan and check operate on Python source with AST parsing and do not import target modules. Optional external analysis is a separate operation.
- **The current working directory selects the project root**
  - Impact: Users and automation must invoke commands from the intended repository root; paths outside it are rejected.
  - Notes: The CLI treats the current working directory as the project root. It does not search parent directories or accept a separate root option in v0.1.
- **Inspected Python source is UTF-8**
  - Impact: A file that is not valid UTF-8 is not silently skipped or interpreted using a platform default encoding.
  - Notes: ContractLedger reads inspected Python source as UTF-8 and reports invalidly decoded source as a finding.
- **Distribute the package as a standard wheel and source distribution**
  - Impact: Release automation and installed-package behavior must be verified against built artifacts, not only the source checkout.
  - Notes: ContractLedger is distributed through standard Python wheel and source distribution artifacts, with setuptools and setuptools-scm providing build metadata.
- **CrossHair and BasedPyright remain external optional processes**
  - Impact: Their output, execution behavior, and environment requirements remain outside native discovery and require an explicit trust decision.
  - Notes: CrossHair and BasedPyright are invoked as external optional tools and are not part of the native mandatory runtime.
- **ContractLedger configuration and baseline live under the repository ledger directory**
  - Impact: The approved contract set and its configuration are reviewable repository state and must remain aligned with implementation and CI.
  - Notes: The repository commits ContractLedger configuration and its approved baseline under `.ledger/contractledger/`.

# Context and Scope

Users invoke the CLI from a repository root. ContractLedger reads Python source and repository configuration, optionally reads or writes a local approved baseline, and emits human-readable or structured JSON output. It delegates optional checks to external CrossHair and BasedPyright processes. See `contractledger/cli.py` and `contractledger/runners.py`.

## Business Context

- **User or coding agent invokes the ContractLedger CLI** -> ContractLedger CLI
  - Users and coding agents provide a command, arguments, and optional source path. The CLI returns human-readable output or versioned JSON on standard output and reports a command result through its process exit status.

## Technical Context

- **ContractLedger reads local Python source** -> Repository Python source
  - The discovery component reads `.py` files under the selected repository root, decodes them as UTF-8, parses their ASTs, and returns discovered symbols and findings without importing target modules.
- **ContractLedger reads repository configuration** -> `.ledger/contractledger/config.toml`
  - The CLI loads `.ledger/contractledger/config.toml` relative to the current working directory and uses validated analysis, contract, and verification settings.
- **ContractLedger compares and explicitly writes the approved baseline** -> `.ledger/contractledger/baseline.json`
  - The baseline component reads and validates the stored contract payload, compares it with a complete repository scan, and writes replacement state only through explicit baseline acceptance.
- **ContractLedger delegates symbolic verification to CrossHair** -> CrossHair executable
  - The CrossHair runner locates the optional executable and invokes it with the target path and configured or command-line timeout. Output and exit status are delegated.
- **ContractLedger delegates type checking to BasedPyright** -> BasedPyright executable
  - The BasedPyright runner locates the optional executable and invokes it with the target path. Output and exit status are delegated.
- **CI consumes the JSON and exit-code interface** -> GitHub Actions CI
  - CI invokes the same ContractLedger CLI as developers and agents, parses versioned JSON where requested, and uses the process exit status as a deterministic gate.

# Solution Strategy

Discovery uses Python AST parsing rather than importing inspected modules. Validation checks contract declarations and configured public API requirements. An explicit approval step records the repository-wide contract payload, and subsequent checks report drift. Symbolic and type analysis remain separate opt-in operations. See `README.md`.

## Strategy Items

## Use AST discovery instead of importing target modules

**Drivers:** quality-0017, quality-0020
**Constraints:** constraint-0031, constraint-0033
**Related ADRs:** adr-0059

## Strategy

Read source as UTF-8 and parse it with Python's AST to discover declaration structure without importing inspected modules.

## Trade-offs

This keeps native discovery predictable and avoids target import side effects, but provides syntactic declaration facts rather than semantic proof.

## Separate declaration validation from execution-based verification

**Drivers:** quality-0020, quality-0017
**Constraints:** constraint-0031, constraint-0035
**Related ADRs:** adr-0059, adr-0061

## Strategy

Keep AST discovery, declaration validation, and baseline comparison in the native path. Run CrossHair and BasedPyright only through explicit optional commands.

## Trade-offs

The split preserves a small non-executing core but leaves deeper analysis dependent on separate tools and their trust boundaries.

## Require explicit approval before replacing the baseline

**Drivers:** quality-0019
**Constraints:** constraint-0036
**Related ADRs:** adr-0060

## Strategy

Treat baseline acceptance as an explicit command after full contract review; verification commands report drift and never update the baseline.

## Trade-offs

The approver must perform an additional review step, but accidental contract approval cannot be hidden inside a passing check.

## Compare the repository-wide baseline even for targeted checks

**Drivers:** quality-0019, quality-0022
**Constraints:** constraint-0032
**Related ADRs:** adr-0060

## Strategy

Validate the requested path and compare the baseline against the complete repository contract set, so unrelated drift cannot be masked by a narrow target.

## Trade-offs

A targeted check may fail because another file changed an approved contract, which requires repository-level investigation.

## Separate machine JSON from the human dashboard

**Drivers:** quality-0018, quality-0022
**Constraints:**
**Related ADRs:** adr-0080

## Strategy

Emit JSON from structured CLI commands and render a separate terminal dashboard for people.

## Trade-offs

The dashboard can evolve as presentation without becoming a machine compatibility surface; agents must use JSON rather than parse terminal formatting.

## Keep symbolic and type verification external and optional

**Drivers:** quality-0020, quality-0017
**Constraints:** constraint-0030, constraint-0035
**Related ADRs:** adr-0061

## Strategy

Declare CrossHair and BasedPyright in an optional verification extra and invoke their executables only when the user explicitly selects the corresponding command.

## Trade-offs

The core keeps zero mandatory runtime dependencies, while deeper checks require optional installation and an appropriate trust decision.

# Building Block View

- `contractledger/cli.py` orchestrates commands and output.
- `contractledger/contracts.py` discovers symbols and parses contracts.
- `contractledger/checks.py` validates discovered declarations.
- `contractledger/model.py` defines shared result models.
- `contractledger/config.py` loads repository configuration.
- `contractledger/baseline.py` stores and compares approved contracts.
- `contractledger/runners.py` invokes optional verification tools.
- `contractledger/view.py` renders the terminal dashboard.

## Whitebox Repository workspace and local execution context

## Motivation

Place the ContractLedger application in its actual local operating context: a Python repository selected by the current working directory, with reviewable configuration and baseline files and optional CI or verifier processes.

## Contained building blocks

- ContractLedger command-line application (`block-0050`).
- Repository Python source, configuration, and approved baseline under the selected checkout.
- Optional external verification tools and CI jobs that invoke the public CLI.

## Important interfaces

The checkout is the source of inspected code and repository settings. Optional tools are selected explicitly and remain outside the mandatory runtime.

## Whitebox CLI orchestration and human dashboard

## Motivation

Keep command dispatch and presentation at the application boundary so native analysis, baseline handling, and optional subprocesses share predictable CLI behavior.

## Contained building blocks

- `contractledger.cli` parses commands, resolves the working-directory project root, and coordinates operations.
- `contractledger.model` carries structured findings and results.
- `contractledger.view` renders the human dashboard separately from JSON.

## Important interfaces

Implements the command-line and JSON interface. Machine clients consume structured output and exit status rather than dashboard text.

## Whitebox Source discovery and declaration checks

## Motivation

Discover declaration structure and validate configured contract syntax without importing inspected modules.

## Contained building blocks

- `contractledger.contracts` reads Python source as UTF-8 and parses its abstract syntax tree to discover declarations.
- `contractledger.checks` validates declarations and configured public-contract requirements.

## Important interfaces

Produces structured contract data and findings for the CLI and baseline comparison. Syntax or decoding failures remain visible as findings.

## Whitebox Configuration and approved baseline

## Motivation

Keep repository settings and approved contract state explicit, reviewable, and separate from ordinary verification.

## Contained building blocks

- `contractledger.config` loads and validates project configuration.
- `contractledger.baseline` validates the stored payload, compares repository-wide contracts, and atomically writes state only through explicit acceptance.

## Important interfaces

A normal check reports added, changed, or removed contracts without updating the baseline. Baseline acceptance is a separate user action.

## Whitebox Optional verification runners

## Motivation

Offer deeper symbolic and type analysis without expanding the native runtime or importing verifier libraries into ContractLedger.

## Contained building blocks

`contractledger.runners` locates and invokes CrossHair and BasedPyright as external processes only when the corresponding command is selected. Packaging declares them in an optional verification extra.

## Important interfaces

The runner delegates subprocess output and exit status. Symbolic execution can execute analyzed target code, so the caller must trust the target or provide an appropriate external sandbox.

### Level 1

#### ContractLedger command-line application

**Parent:** block-0074
**Interfaces:** block-0051
**Location:** Local repository root selected by the current working directory, Installed Python console entry point
**Fulfilled requirements:** content-0023, content-0024, content-0025, content-0026, content-0027, content-0028
**Risks:** risk-0065, risk-0066

## Purpose and responsibility

ContractLedger is a local Python command-line application for discovering and validating declared contracts in a repository. It reads repository configuration, inspects Python source without importing target modules, compares the full repository contract set with an explicitly approved baseline, and reports human-readable or versioned JSON results. Optional symbolic and type analysis runs through separate external tools.

## Boundary

ContractLedger validates declarations and reports baseline drift. It does not infer effects, prove implementation correctness, or make external verifiers part of its mandatory runtime.

## Interfaces

### Command-line and JSON interface

**Providers:** ContractLedger CLI
**Consumers:** Python developers, Coding agents, CI jobs
**Protocol:** Console arguments, stdout/stderr, schema-versioned JSON where requested, and process exit status 0, 1, or 2.

## Syntax and semantics

Users invoke the `contractledger` console script or `python -m contractledger` from the intended repository root. Commands accept their documented arguments and optional source path. Structured commands can emit schema-versioned JSON on stdout; the separate `view` command renders a human dashboard.

## Failure cases

The process exit status distinguishes success, findings, and invalid or unavailable command input. Configuration and source inspection failures are reported rather than silently treated as valid results. JSON output is a machine interface; dashboard formatting is not.

# Runtime View

A check loads configuration and scans the requested target. For a targeted check it also scans the repository to compare the complete approved baseline. It validates target symbols and reports source, contract and baseline findings. Baseline acceptance is a separate explicit approval action. See `contractledger/cli.py` and `README.md`.

## Scan and check repository contracts

A developer or CI job runs `contractledger check` from the repository root. ContractLedger loads the repository configuration, inspects the requested source and the complete repository contract set, validates declarations, and compares the full set with the approved baseline. The CLI reports findings and drift without changing the baseline. JSON mode preserves the machine interface; the process exit status communicates the result.

## Explicitly accept the repository baseline

A maintainer reviews the complete proposed contract set and runs `contractledger baseline accept` from the repository root. ContractLedger performs the configured scan and atomically replaces the local approved baseline only through this explicit acceptance command. Subsequent checks compare against the newly approved payload.

## Run an explicitly selected external verifier

A user explicitly selects `contractledger verify` or `contractledger typecheck`. ContractLedger locates the corresponding optional executable and launches it as an external process with the requested target. For CrossHair, the selected timeout is passed to the subprocess. The runner delegates external stdout, stderr, and exit status; it does not turn optional verification into native source discovery.

# Deployment View

ContractLedger is distributed as a Python package with a `contractledger` console entry point and can also run as `python -m contractledger`. Repository configuration and baseline data reside under `.ledger/contractledger/`. CI can invoke the same CLI against a checkout. See `pyproject.toml` and `README.md`.

## Local package, repository state, and CI deployment

## Environment

ContractLedger is distributed as a Python wheel and source distribution for Python 3.12 and newer. Users can invoke the `contractledger` console entry point or `python -m contractledger` from a local repository checkout.

## Repository state

The checkout contains Python source and the `.ledger/contractledger/` configuration and approved baseline. The current working directory selects the repository root. CI checks the same checkout and invokes the public CLI; optional verifier dependencies are installed only in jobs that select them.

## Operational boundary

This record describes local package and CI use. It does not imply a hosted documentation site or external publication.

# Cross-cutting Concepts

Contracts use PEP 316-style preconditions, postconditions, exception declarations and class invariants. Effects are declared metadata, not inferred or enforced behavior. JSON output and exit codes support automation. Source scanning fails closed when targets cannot be inspected or parsed. See `README.md`.

## System context and trust boundaries

```text
Developer / coding agent ----.                    .----> JSON and exit status
                              \                  /
CI ---------------------------> ContractLedger CLI ----> Human dashboard
                                      |  |  |
                                      |  |  `----> Repository configuration
                                      |  `-------> Approved baseline
                                      `----------> Repository Python source
                                      |
                                      `-- optional external processes
                                          CrossHair (may execute target code)
                                          BasedPyright
```

**Caption:** ContractLedger actors, local state, and optional external verifiers

## Native scan, check, and baseline flow

```text
check command
    |-- inspect requested source
    |        `-- UTF-8 read -> AST discovery -> declaration validation --.
    `-- scan complete repository contract set --------------------------+
                                                                         v
                                                            compare with baseline
                                                                         |
                                                            report findings/drift
                                                                         |
                                                            human output or JSON

baseline accept -> review full repository set -> atomic baseline replacement
ordinary check  -X-> writes to the approved baseline
```

**Caption:** Non-importing discovery, validation, and explicit baseline approval

## Separate declaration checks from implementation verification

## Principle

ContractLedger distinguishes declaration inspection from evidence about implementation behavior. The native path parses docstring declarations and validates configured contract syntax without importing targets. Baseline comparison records approval and reports declaration drift; it does not prove that code satisfies a declaration. Effects remain descriptive metadata. Optional CrossHair and BasedPyright processes provide separate analyses, with symbolic execution retaining a target-code trust boundary.

## Applies to

Source discovery, declaration validation, baseline approval, machine output, and optional external verification.

# Architecture Decisions

The implementation decisions below are recorded as ADRs and linked to the source behaviors and constraints they address. The main choices are non-importing AST discovery, explicit repository-wide baseline approval, and external opt-in symbolic/type verification. These choices do not establish implementation correctness. See the accepted ADR records and `README.md`.

## Use AST parsing without importing inspected modules

**Document version:** 6

## Context

Native discovery needs declaration structure from arbitrary repository source. Importing inspected modules could execute top-level side effects and make discovery depend on runtime dependencies.

## Decision

Read source as UTF-8 and parse it with Python’s AST. Keep discovery and declaration validation in the native non-importing path.

## Consequences

Discovery is predictable and avoids target import side effects, but reports syntactic declarations rather than proving runtime behavior.

## Alternatives considered

- Import target modules: rejected because importing can execute user code and requires import-time dependencies.
- Treat declarations as semantic proof: rejected because AST parsing cannot establish implementation correctness.

## Require explicit approval before replacing the baseline

**Document version:** 6

## Context

Repository contract declarations need a reviewable approved state so changes can be detected. Automatically updating this state during verification would silently approve contract drift.

## Decision

Make baseline acceptance a distinct explicit command. Ordinary scan and check operations compare the full repository contract set and report drift without writing the baseline.

## Consequences

The approver performs an additional review step, but a passing check cannot hide baseline replacement. Targeted checks still detect unrelated repository-wide drift.

## Alternatives considered

- Update the baseline automatically after a successful check: rejected because verification must not imply approval.
- Compare only the requested file: rejected because it could mask changes elsewhere in the approved repository set.

## Keep symbolic and type verification external and optional

**Document version:** 6

## Context

Symbolic execution and strict type checking add useful analysis but require external packages and have execution behavior distinct from native AST discovery. CrossHair can execute analyzed target code.

## Decision

Keep CrossHair and BasedPyright in an optional verification extra and invoke them only through explicit commands as external processes. Keep mandatory runtime dependencies empty.

## Consequences

The core install stays small and native discovery remains separate from execution. Users must install the chosen verifier and must trust target code or use an appropriate sandbox for symbolic execution.

## Alternatives considered

- Make both tools mandatory dependencies: rejected because it expands runtime installation and dependency surface.
- Run verifiers implicitly during scan or check: rejected because execution and trust boundaries must remain explicit.

## Separate machine-readable output from the human dashboard

**Document version:** 6

## Context

CI jobs and coding agents need stable structured findings and exit behavior. A terminal dashboard is optimized for people and can change independently of the machine interface.

## Decision

Keep JSON output on structured commands and render a separate human dashboard through `view`. Machine clients consume versioned JSON and process exit status rather than parsing terminal presentation.

## Consequences

The human view can evolve without becoming a compatibility surface for automation. Structured output and exit behavior remain explicit interfaces that need regression coverage.

## Alternatives considered

- Parse the human dashboard in automation: rejected because presentation text is not a stable machine contract.
- Mix dashboard formatting into JSON output: rejected because it would make machine parsing ambiguous.

# Quality Requirements

The project emphasizes machine-readable findings, typed interfaces and repeatable verification. Repository checks include pytest, Ruff, strict BasedPyright, self-scan and baseline comparison, and release artifact validation. See `README.md` and `pyproject.toml`.

## Quality Requirements Overview

| Title                                        | Category         | Measure                                                                                                                                                      | Scenarios    |
| -------------------------------------------- | ---------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------ | ------------ |
| Non-importing, fail-closed source inspection | safety           | Native scan/check parses source without importing target modules and reports unreadable, invalid UTF-8, or invalid syntax as nonzero findings.               | quality-0062 |
| Explicit repository-wide baseline integrity  | integrity        | Ordinary checks report added, changed, or removed repository contracts without changing baseline bytes; replacement occurs only through explicit acceptance. | quality-0063 |
| Deterministic machine-readable CLI results   | interoperability | For identical repository state and configuration, repeated JSON commands return identical ordered findings and the same exit status.                         | quality-0064 |

## Quality Scenarios

| Title                                                        | Quality          | Stimulus                                                                                          | Response measure                                                                                  |
| ------------------------------------------------------------ | ---------------- | ------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------- |
| Inspect source without executing target modules              | safety           | Run scan or check when a target module has top-level code that would be observable if imported.   | Zero target modules are imported or executed during native discovery.                             |
| Detect contract drift without changing the approved baseline | integrity        | Change an approved contract declaration and run check without invoking baseline acceptance.       | At least one drift entry is reported and baseline bytes are identical before and after the check. |
| Emit deterministic machine-readable findings                 | interoperability | Run the same JSON-producing command repeatedly with unchanged repository state and configuration. | Two repeated runs produce identical JSON data and the same exit status for unchanged inputs.      |

# Risks and Technical Debt

Contract syntax validation and baseline stability do not establish implementation correctness. Effects are not inferred or enforced. CrossHair executes analyzed code and requires trusted targets or an external sandbox; absence of a counterexample is not proof. See `README.md`.

## Risk Overview

| Title                                                            | Severity | Probability | Mitigation                                                                                                                                                                  | Notes                                                                                                                                                                                                                                                           |
| ---------------------------------------------------------------- | -------- | ----------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Contract declarations may be mistaken for implementation proof   | high     | medium      | State the limits of declaration and baseline checks in the README, contracts guide, verification guide, and security guide; keep symbolic verification explicitly separate. | ContractLedger validates declarations and compares them with an approved baseline, but neither establishes that implementation behavior satisfies those declarations. Effect metadata remains descriptive, and optional symbolic analysis is not general proof. |
| Optional symbolic verification can execute untrusted target code | high     | medium      | Run symbolic verification only on trusted targets or inside an appropriate external sandbox; retain explicit opt-in invocation and security documentation.                  | CrossHair may execute target code during symbolic analysis, so untrusted modules can cause side effects. Invoke it only for trusted targets or inside an appropriate external sandbox.                                                                          |

# Glossary

- **Contract**: docstring declarations such as preconditions, postconditions and invariants.
- **Effects**: declared metadata describing intended effects, without enforcement.
- **Baseline**: explicitly approved repository-wide contract payload used for drift detection.
- **Drift**: an added, changed or removed approved contract relative to the baseline.

See `README.md`.

| Term              | Definition                                                                                                                                                      |
| ----------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Contract          | A documented declaration of preconditions, postconditions, exception conditions, or class invariants that ContractLedger discovers and validates syntactically. |
| Effect            | Declared metadata about intended effects. ContractLedger records the declaration but does not infer or enforce runtime effects.                                 |
| Approved baseline | The repository-wide contract payload explicitly approved for later comparison. A normal check does not update it.                                               |
| Contract drift    | An added, changed, or removed contract difference between the current repository scan and the approved baseline.                                                |
| Finding           | A structured report item describing a source, declaration, configuration, verification, or baseline result.                                                     |
