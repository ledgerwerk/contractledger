---
title: "Architecture Documentation"
version: 19
generator: "archledger 0.4.1.dev3+gebfeff07e"
arc42_template_version: "9.0-EN"
---

# Architecture Documentation

Generated from archledger records. Do not edit this generated file directly.

# Introduction and Goals

ContractLedger provides a verification and contract-baseline policy surface for Python docstring contracts for developers, coding agents and CI. It discovers contracts without importing target modules, validates declarations, and detects changes against a repository-wide snapshot. Manual mode is the default and retains explicit approval; repositories may opt into managed synchronization for generated contract state. Optional tools provide symbolic verification with CrossHair, concrete property testing with Hypothesis, and type analysis with BasedPyright. See `README.md`.

## Requirements Overview

| Title                                                              | Priority | Source                                                       | Stakeholders                             | Quality goals              |
| ------------------------------------------------------------------ | -------- | ------------------------------------------------------------ | ---------------------------------------- | -------------------------- |
| Discover declarations without importing targets                    | must     | ContractLedger source behavior and release-readiness handoff | content-0013, content-0014, content-0015 | quality-0017, quality-0020 |
| Validate declaration syntax and configured public contracts        | must     | ContractLedger source behavior and release-readiness handoff | content-0013, content-0016               | quality-0017               |
| Protect repository-wide baseline integrity under explicit policy   | must     | ContractLedger source behavior and release-readiness handoff | content-0013, content-0014, content-0016 | quality-0019               |
| Provide deterministic JSON and exit behavior for automation        | must     | ContractLedger source behavior and release-readiness handoff | content-0014, content-0015               | quality-0018               |
| Provide a human dashboard with minimal runtime dependencies        | should   | ContractLedger source behavior and release-readiness handoff | content-0013, content-0016               | quality-0020, quality-0022 |
| Offer opt-in verification and type analysis through optional tools | should   | ContractLedger source behavior and release-readiness handoff | content-0013, content-0014, content-0015 | quality-0020               |

## Quality Goals

| Title                                | Priority | Scenario                                                                                                                                                                                                                                         |
| ------------------------------------ | -------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| Fail-closed source inspection        | 1        | Given an outside-root, unreadable, invalid UTF-8, or syntactically invalid target, scan/check returns an error finding and a nonzero status.                                                                                                     |
| Deterministic machine output         | 1        | Repeated identical JSON commands emit schema_version 1 with sorted keys and the same success or failure exit class.                                                                                                                              |
| Explicit baseline policy semantics   | 1        | Added, changed, or removed declarations make diff non-clean; acceptance and managed sync refuse to write when source or contract validation fails.                                                                                               |
| Minimal runtime dependency footprint | 1        | Python 3.11 and newer use standard-library tomllib without a runtime compatibility dependency; CrossHair and BasedPyright are installed only through the optional verify extra; Hypothesis is installed through the optional verification extra. |
| Typed package surface                | 1        | The built wheel contains contractledger/py.typed and basedpyright contractledger passes in the release-quality job.                                                                                                                              |
| Repository-scale simplicity          | 2        | A path-scoped check validates its target and still compares the complete repository contract set with the approved baseline.                                                                                                                     |

## Stakeholders

| Title                               | Contact                                            | Expectations                                                                                                                                                                                  |
| ----------------------------------- | -------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Python developer                    | ContractLedger developer and repository maintainer | Discover declarations without importing target modules, See actionable validation and baseline drift findings, Review the entire contract set before approval                                 |
| Coding agent                        | Agent harness operating in a source repository     | Consume versioned JSON and deterministic exit codes, Inspect target declarations before and after edits, Respect manual approval and use sync only when managed mode is explicitly configured |
| CI and release maintainer           | Repository CI and release configuration            | Run the supported Python matrix and static checks, Gate on contract validation and approved baseline drift, Verify release artifacts and installed version behavior                           |
| Contract approver and code reviewer | Repository code review process                     | Review the complete contract diff and its rationale, Distinguish declaration changes from implementation changes, Retain repository review as the baseline trust boundary                     |

# Architecture Constraints

The package supports Python 3.11 or newer. It uses the standard-library `tomllib` to parse configuration, with no TOML compatibility dependency. CrossHair and BasedPyright are optional in the `verify` extra; Hypothesis is optional in the `verification` extra. Packaging uses setuptools and setuptools-scm. See `pyproject.toml`.

- **Python support starts at 3.11**
  - Impact: Earlier interpreter versions are unsupported and must not be represented as passing CI lanes.
  - Notes: Python 3.11 is the minimum supported runtime. Configuration parsing uses the standard-library `tomllib`. Runtime metadata, CI, packaging, and syntax tooling must agree with this support boundary; Python versions before 3.11 are not supported.
- **Keep runtime dependencies minimal**
  - Impact: Additional runtime dependencies beyond the conditional TOML parser compatibility requirement increase installation and maintenance cost; verifier and development tooling remain optional.
  - Notes: The runtime dependency footprint remains minimal. Python 3.11 and newer use standard-library `tomllib` for configuration parsing, so no compatibility dependency is required. Optional verifier and development tools remain separate dependency groups.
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
- **Verification and type-checking tools remain external and optional**
  - Impact: Their output, execution behavior, and environment requirements remain outside native discovery and require an explicit trust decision. Worker processes do not sandbox target or strategy code.
  - Notes: CrossHair and Hypothesis verification, and BasedPyright type checking, remain optional tools invoked through explicit commands and external worker processes rather than the native mandatory runtime.
- **ContractLedger baseline configuration and snapshot live under the ledger directory**
  - Impact: The approved contract set and its configuration are reviewable repository state and must remain aligned with implementation and CI.
  - Notes: The repository keeps ContractLedger configuration and its repository-wide contract snapshot under `.ledger/contractledger/`. Manual mode treats the snapshot as an explicitly approved baseline. Managed mode treats it as generated state that can be synchronized only after source and contract validation succeeds. Both configuration and snapshot remain reviewable repository data aligned with implementation and CI.
- **Keep machine-readable CLI output isolated**
  - Impact: JSON stdout remains parseable while diagnostics and delegated pytest output use stderr.
  - Notes: Native JSON commands must emit one parseable structured document on stdout. Progress, diagnostics, and delegated pytest output are routed to stderr when JSON is requested. Text-only human commands may use stdout for their presentation. This keeps machine clients independent from human-readable output and makes subprocess status and report data separately consumable.

# Context and Scope

Users invoke the CLI from a repository root. ContractLedger reads Python source and repository configuration, optionally reads or writes a local contract snapshot according to the configured manual or managed baseline policy, and emits human-readable or structured JSON output. It preserves legacy direct CrossHair invocation and can run structured condition-level verification with CrossHair and Hypothesis workers. It delegates type checking to BasedPyright. See `contractledger/cli.py`, `contractledger/verification.py`, and `contractledger/runners.py`.

## Business Context

- **User or coding agent invokes the ContractLedger CLI** -> ContractLedger CLI
  - Users and coding agents provide a command, arguments, and optional source path. The CLI returns human-readable output or versioned JSON on standard output and reports a command result through its process exit status.

## Technical Context

- **ContractLedger reads local Python source** -> Repository Python source
  - The discovery component reads `.py` files under the selected repository root, decodes them as UTF-8, parses their ASTs, and returns discovered symbols and findings without importing target modules.
- **ContractLedger reads repository configuration** -> `.ledger/contractledger/config.toml`
  - The CLI loads `.ledger/contractledger/config.toml` relative to the current working directory and uses validated analysis, contract, and verification settings.
- **ContractLedger reads and writes configured baseline state** -> `.ledger/contractledger/baseline.json`
  - The baseline component reads and validates the stored contract payload, compares it with a complete repository scan, and writes replacement state only through the explicit operation permitted by configuration: human-reviewed `baseline accept` in manual mode or validated `baseline sync` in managed mode. Both write paths use the same deterministic atomic snapshot writer.
- **ContractLedger delegates symbolic verification to CrossHair** -> CrossHair executable
  - The CrossHair runner locates the optional executable and invokes it with the target path and configured or command-line timeout. Output and exit status are delegated.
- **ContractLedger delegates type checking to BasedPyright** -> BasedPyright executable
  - The BasedPyright runner locates the optional executable and invokes it with the target path. Output and exit status are delegated.
- **CI consumes the JSON and exit-code interface** -> GitHub Actions CI
  - CI invokes the same ContractLedger CLI as developers and agents, parses versioned JSON where requested, and uses the process exit status as a deterministic gate.

# Solution Strategy

Discovery uses Python AST parsing rather than importing inspected modules. Validation checks contract declarations and configured public API requirements. Baseline behavior is selected explicitly by repository configuration: manual mode requires a human-reviewed acceptance, while managed mode provides validated synchronization of the generated repository-wide snapshot. Scan, check, and diff remain read-only in both modes. Symbolic and type analysis remain separate opt-in operations. See `README.md`.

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

Keep AST discovery, declaration validation, and baseline comparison in the native path. Preserve the legacy direct CrossHair behavior. Run CrossHair symbolic analysis and Hypothesis concrete property testing through explicit optional verification commands, and BasedPyright through the explicit type-check command. Structured verification reports each backend attempt per condition and never treats concrete examples as symbolic confirmation.

## Trade-offs

The split preserves a small non-executing core but leaves deeper analysis dependent on separate optional tools and their trust boundaries. Worker isolation limits failure propagation but is not a security sandbox.

## Use explicit baseline policy with managed synchronization

**Drivers:** quality-0019
**Constraints:** constraint-0036
**Related ADRs:** adr-0060

## Strategy

Make baseline behavior an explicit repository policy. Manual mode remains the default and requires reviewed `baseline accept`. In opted-in managed mode, `baseline sync` is the explicit command that validates source and contracts before atomically updating the generated snapshot. Scan, check, and diff never write the baseline.

## Trade-offs

Manual mode retains its human review boundary. Managed mode avoids duplicating approval where another workflow already governs behavior changes, while preserving drift detection and fail-closed validation.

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
**Constraints:** constraint-0083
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

Declare CrossHair and BasedPyright in an optional verification extra and invoke their executables only when the user explicitly selects the corresponding command. Keep Hypothesis in its own optional verification extra.

## Trade-offs

The native runtime remains small. Python 3.11 and newer provide standard-library `tomllib`, so no compatibility parser dependency is needed. Deeper verification requires optional installation and an appropriate trust decision.

# Building Block View

- `contractledger/cli.py` orchestrates commands and output.
- `contractledger/contracts.py` discovers declarations and parses clauses.
- `contractledger/exports.py` resolves statically declared public exports.
- `contractledger/signatures.py` records canonical callable signatures.
- `contractledger/effects.py` validates effect metadata and collects conservative purity facts.
- `contractledger/checks.py` validates discovered declarations.
- `contractledger/model.py` defines shared contract and result models.
- `contractledger/config.py` loads repository configuration.
- `contractledger/baseline.py` stores and compares approved contracts.
- `contractledger/scan_cache.py` maintains disposable per-file scan results.
- `contractledger/runners.py` launches optional CrossHair workers.
- `contractledger/verification.py` aggregates condition-level backend evidence.
- `contractledger/hypothesis_backend.py` and `contractledger/hypothesis_worker.py` implement concrete testing.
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

## Whitebox Shared source, effect, and impact analysis

## Motivation

Share one deterministic, import-free AST graph between effect analysis, Git change mapping, and test-impact planning. Keep unknown behavior explicit so static effect inventory and test selection can explain their limits.

## Contained building blocks

- `contractledger.analysis` extracts symbol identities, source spans, dependency edges, fingerprints, reverse closures, and old/new Git changes.
- `contractledger.effect_analysis` propagates versioned effect rules through the shared graph and emits deterministic witnesses and policy findings.
- `contractledger.impact` combines changed symbols, graph closure, and stored test evidence to select tests or require a full run.

## Important interfaces

Analysis reads source without importing target modules and serializes relative paths with stable ordering. Effect reports separate declared, inferred, and unresolved behavior. Impact plans preserve pytest node IDs and expose evidence quality, unresolved edges, and fallback reasons. Heuristic resolution is not proof that an edge or effect set is complete.

## Whitebox Incremental execution and runtime evidence

## Motivation

Keep incremental execution explainable and disposable. Preserve the full pytest and contract-verification paths, and isolate irreversible Python audit hooks from the parent CLI process.

## Contained building blocks

- `contractledger.testing` runs pytest with full, learning, changed, and observed modes using the current interpreter.
- `contractledger.pytest_plugin` captures collection and test-phase outcomes; `contractledger.evidence` combines these manifests with optional Coverage.py contexts and stores versioned per-test mappings in SQLite.
- `contractledger.runtime` installs bounded audit observation in a dedicated pytest child; `contractledger.runtime_plugin` supplies active test context.
- `contractledger.verification_cache` fingerprints contract dependencies and reuses only valid passing per-symbol reports.

## Important interfaces

Testmon and pytest-cov are optional. Missing, stale, incomplete, or uncertain impact evidence causes full-suite fallback. Runtime reports retain effect categories and relative attribution without event arguments or resource contents; audit observation is not a security sandbox. Verification failures, timeouts, and unsupported results are never cached as passing evidence.

## Whitebox CLI orchestration and human dashboard

## Motivation

Place command dispatch and presentation at the application boundary so native analysis, baseline handling, incremental planning, and optional subprocesses share predictable CLI behavior.

## Contained building blocks

- `contractledger.cli` parses commands, resolves the working-directory project root, and coordinates analysis, baseline, test, and verification operations.
- `contractledger.model` carries structured findings, export identities, signatures, declaration categories, and scan results.
- `contractledger.view` renders the human dashboard separately from JSON and includes effect inventory and evidence freshness summaries.

## Important interfaces

The CLI offers scan summaries, symbol details, public and declaration-focused filters, focused export and signature inspection, non-executing verifier preflight, effects inventory/check/graph/runtime commands, conservative impact planning, and full/learn/changed pytest modes. Machine clients consume versioned structured output and exit status rather than dashboard text. Existing checks and baseline behavior remain separate from best-effort effect reports. Incremental and runtime commands preserve pytest status and explain fallback or incomplete evidence. Pure-only verification remains opt-in; its metadata is not a safety guarantee.

## Whitebox Source discovery and declaration checks

## Motivation

Discover public contract structure and validate configured declaration syntax without importing inspected modules.

## Contained building blocks

- `contractledger.contracts` reads Python source as UTF-8 and parses its abstract syntax tree to discover declarations.
- `contractledger.exports` resolves static `__all__` declarations and import aliases, including export origin identities and unresolved or cyclic targets.
- `contractledger.signatures` creates canonical callable signatures from syntax trees.
- `contractledger.effects` validates effect names and collects conservative purity facts, such as direct self mutation or global writes.
- `contractledger.checks` validates behavior clauses, effects metadata, and configured public-contract requirements.
- `contractledger.scan_cache` stores disposable checksummed per-file scan results keyed by source and analysis configuration.

## Important interfaces

Produces structured contract data and findings for the CLI and baseline comparison. Behavior clauses, effect declarations, signatures, and public exports remain separate contract properties. Syntax, decoding, export-resolution, and cache-integrity failures remain visible or recover by rescanning as appropriate. Native discovery never imports target modules.

## Whitebox Configuration and policy-controlled baseline

## Motivation

Keep repository settings and contract snapshot policy explicit, reviewable, and separate from ordinary verification.

## Contained building blocks

- `contractledger.config` loads and validates project configuration, including baseline mode, effect vocabulary extensions, cache settings, and signature-protection policy.
- `contractledger.baseline` validates the stored payload, compares repository-wide contracts, and atomically writes state through explicit acceptance in manual mode or validated synchronization in managed mode. Schema 2 records export, signature, behavior, and effects drift separately while reading schema-1 baselines.

## Important interfaces

A normal check reports drift without updating the baseline. Implementation-body hashes do not block changes. Manual acceptance remains a separate user action. Managed synchronization is available only when the repository opts in and discovery and contract validation pass.

## Whitebox Optional verification runners

## Motivation

Offer deeper symbolic, concrete, and type analysis without expanding the native runtime or importing verifier libraries into ContractLedger's CLI process.

## Contained building blocks

`contractledger.verification` inventories conditions, selects backends, applies assurance policy, and aggregates condition-level evidence. `contractledger.runners` launches CrossHair target workers, while `contractledger.hypothesis_backend` launches `contractledger.hypothesis_worker`. BasedPyright, CrossHair, and Hypothesis remain optional dependencies. Their behavior is selected explicitly through `verify` or `typecheck` commands.

## Important interfaces

The legacy `verify PATH` invocation preserves direct CrossHair delegation. Structured verification emits schema-versioned target and condition records, including independent backend attempts, source locations, diagnostics, example counts, time budgets, and coverage gaps. CrossHair's `--timeout` remains per condition; `--total-timeout` bounds the complete structured run. `strict-symbolic` requires CrossHair confirmation, while `tested` accepts sufficient concrete Hypothesis examples without calling them proof.

Execution workers isolate verifier failures and support bounded runs. They execute target and strategy code and are not security sandboxes.

### Level 1

#### ContractLedger command-line application

**Parent:** block-0074
**Interfaces:** block-0051
**Location:** Local repository root selected by the current working directory, Installed Python console entry point
**Fulfilled requirements:** content-0023, content-0024, content-0025, content-0026, content-0027, content-0028
**Risks:** risk-0065, risk-0066

## Purpose and responsibility

ContractLedger is a local Python command-line application for discovering and validating declared contracts in a repository. It reads repository configuration, inspects Python source without importing target modules, resolves public exports, records callable signatures, separates behavior clauses from effects metadata, compares the full repository contract set with the configured baseline, and reports human-readable or versioned JSON results. Manual mode requires explicit acceptance; managed mode is opt-in and provides validated synchronization of generated state. Optional CrossHair symbolic analysis, Hypothesis concrete property testing, and BasedPyright type checking run through separate external tools. Structured contract verification aggregates backend evidence per condition.

## Boundary

ContractLedger validates declarations and reports baseline drift. It does not attempt complete effect inference or prove that implementation behavior satisfies declarations. Conservative AST checks may flag directly evidenced contradictions. Effect metadata does not establish safety, and optional external verifiers are not part of the native runtime.

## Interfaces

### Command-line and JSON interface

**Providers:** ContractLedger CLI
**Consumers:** Python developers, Coding agents, CI jobs
**Protocol:** Console arguments, stdout/stderr, schema-versioned JSON (native v1 and structured verification v2), and process exit status 0, 1, 2, or 3 for structured assurance results.

## Syntax and semantics

Users invoke the `contractledger` console script or `python -m contractledger` from the intended repository root. Native structured commands emit schema-versioned JSON on stdout; the separate `view` command renders a human dashboard. The legacy `verify PATH` invocation preserves direct CrossHair delegation. Structured verification reports condition-level backend attempts under schema version 2 and supports explicit backend and assurance-policy selection.

## Failure cases

The process exit status distinguishes success, findings, invalid or unavailable command input, and structured assurance that was not established. Verification JSON preserves source locations, counterexamples, engine diagnostics, timeouts, unsupported conditions, and coverage gaps rather than treating missing evidence as confirmation. Dashboard formatting is not a machine interface.

# Runtime View

A check loads configuration and scans the requested target. For a targeted check it also scans the repository to compare the complete configured baseline snapshot. It validates target symbols and reports source, contract, and baseline findings without changing the snapshot. In manual mode, baseline acceptance is a separate explicit approval action. In managed mode, explicit `baseline sync` validates before writing; check and diff remain read-only. See `contractledger/cli.py` and `README.md`.

## Scan and check repository contracts

A developer or CI job runs `contractledger check` from the repository root. ContractLedger loads the repository configuration, inspects the requested source and the complete repository contract set, validates declarations, and compares the full set with the approved baseline. The CLI reports findings and drift without changing the baseline. JSON mode preserves the machine interface; the process exit status communicates the result.

## Write repository baseline according to configured policy

A repository uses `manual` baseline mode by default. In that mode, a maintainer reviews the complete proposed contract set and runs `contractledger baseline accept`; ContractLedger performs the configured scan and atomically replaces the local approved baseline. A repository that explicitly opts into `managed` mode instead runs `contractledger baseline sync` after intentional contract changes. Sync validates source, contracts, and the existing baseline before writing, then requires a clean diff. Ordinary checks remain read-only in both modes.

## Run an explicitly selected external verifier

## Trigger

A user or coding agent explicitly invokes `verify` or `typecheck` for a selected repository path.

## Flow

The CLI keeps a plain `verify PATH` call on the legacy direct CrossHair path. When structured options are selected, ContractLedger inventories behavior conditions, applies the requested backend selection and assurance policy, launches isolated target workers, and aggregates each backend attempt per condition. CrossHair symbolic evidence and Hypothesis concrete examples remain distinct. `typecheck PATH` delegates to BasedPyright.

## Failure cases

Missing optional backends, invalid target or contract source, backend crashes, timeouts, unsupported semantics, and insufficient concrete examples are reported without being inferred as a counterexample. A contract counterexample is preserved and cannot be masked by a later backend attempt. Worker processes are not security sandboxes.

# Deployment View

ContractLedger is distributed as a Python package with a `contractledger` console entry point and can also run as `python -m contractledger`. Repository configuration and baseline data reside under `.ledger/contractledger/`. CI can invoke the same CLI against a checkout. See `pyproject.toml` and `README.md`.

## Local package, repository state, and CI deployment

## Environment

ContractLedger is distributed as a Python wheel and source distribution for Python 3.11 and newer. Configuration parsing uses the standard-library `tomllib` without a compatibility dependency. Users can invoke the `contractledger` console entry point or `python -m contractledger` from a local repository checkout.

## Repository state

The checkout contains Python source and the `.ledger/contractledger/` configuration and approved baseline. The current working directory selects the repository root. CI tests Python 3.11 and newer supported lanes and invokes the public CLI; optional verifier dependencies are installed only in jobs that select them. The publishing workflow checks out the exact release tag and verifies artifact versions and contents before upload.

## Operational boundary

This record describes local package and CI use. It does not imply a hosted documentation site or external publication.

# Cross-cutting Concepts

ContractLedger tracks public exports, canonical callable signatures, behavior clauses, and effects metadata as separate parts of the declared contract surface. Conservative AST checks may report directly evidenced purity contradictions but do not perform complete effect inference or enforce runtime behavior. JSON output and exit codes support automation. Source scanning fails closed when targets cannot be inspected or parsed. See `README.md`.

## System context and trust boundaries

```text
Developer / coding agent ----.                    .----> JSON and exit status
                              \\                  /
CI ---------------------------> ContractLedger CLI ----> Human dashboard
                                      |  |  |
                                      |  |  `----> Repository configuration
                                      |  `-------> Repository contract snapshot
                                      `----------> Repository Python source
                                      |
                                      `-- optional external processes
                                          CrossHair (executes target code)
                                          Hypothesis worker (executes target and strategy code)
                                          BasedPyright
```

**Caption:** ContractLedger actors, repository state, optional verification backends, and execution trust boundaries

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

manual mode:
baseline accept -> human review -> atomic baseline replacement

managed mode:
baseline sync -> source and contract validation -> atomic snapshot write
             -> reload and require clean diff

ordinary check / baseline diff -X-> writes to the baseline
```

**Caption:** Non-importing discovery, validation, and policy-controlled baseline synchronization

## Separate declaration checks from implementation verification

## Principle

ContractLedger distinguishes declaration inspection from evidence about implementation behavior. The native path parses docstring declarations and validates configured syntax without importing targets. It resolves static public exports, records callable signatures, and compares separately represented behavior clauses and effects metadata. Conservative AST checks can flag directly evidenced contradictions, but they do not provide complete effect inference or prove that code satisfies a declaration. Manual mode records a human-approved baseline; explicitly managed mode synchronizes generated state only after validation. Optional CrossHair and BasedPyright processes provide separate analyses, with symbolic execution retaining a target-code trust boundary.

## Applies to

Source discovery, public API and signature tracking, declaration validation, manual approval and managed baseline synchronization, machine output, and optional external verification.

# Architecture Decisions

The implementation decisions below are recorded as ADRs and linked to the source behaviors and constraints they address. The main choices are non-importing AST discovery, explicit repository-wide baseline approval, and external opt-in symbolic verification with CrossHair, concrete property testing with Hypothesis, and type checking with BasedPyright. These choices do not establish implementation correctness. See the accepted ADR records and `README.md`.

## Use AST parsing without importing inspected modules

**Document version:** 19

## Context

Native discovery needs declaration structure from arbitrary repository source. Importing inspected modules could execute top-level side effects and make discovery depend on runtime dependencies.

## Decision

Read source as UTF-8 and parse it with Python’s AST. Keep discovery and declaration validation in the native non-importing path.

## Consequences

Discovery is predictable and avoids target import side effects, but reports syntactic declarations rather than proving runtime behavior.

## Alternatives considered

- Import target modules: rejected because importing can execute user code and requires import-time dependencies.
- Treat declarations as semantic proof: rejected because AST parsing cannot establish implementation correctness.

## Preserve manual approval with opt-in managed synchronization

**Document version:** 19

## Context

Repository contract snapshots need to reveal source changes without allowing verification to hide drift. Some repositories use the baseline itself as a human approval boundary. Others explicitly choose to derive that snapshot after behavior has been approved through a separate workflow.

## Decision

Keep `manual` as the default baseline mode and preserve `contractledger baseline accept` as the explicit human approval operation. Support an opt-in `managed` mode in which `contractledger baseline sync` validates discovery and contracts, validates any existing baseline, writes the deterministic snapshot atomically, reloads it, and requires a clean diff. Scan, check, and baseline diff remain read-only in both modes.

## Consequences

Existing repositories retain manual approval semantics. Managed synchronization is a repository policy for generated state, not approval. CI can still detect stale baselines, and invalid source, invalid contracts, or malformed baselines cannot be synchronized over.

## Alternatives considered

- Make every repository automatically synchronize baselines: rejected because it weakens the default approval boundary.
- Synchronize during check: rejected because verification must remain read-only and CI must detect drift.
- Treat managed synchronization as approval: rejected because it is deterministic bookkeeping under an explicit repository policy, not a human decision.

## Keep optional verification backends isolated and explicit

**Document version:** 19

## Context

Symbolic execution, concrete property testing, and strict type checking add useful analysis but require optional external packages and have execution behavior distinct from native AST discovery. CrossHair and Hypothesis can execute analyzed target code. Hypothesis strategy modules and normal Pydantic validators also run during concrete candidate construction. Python 3.11 is the minimum supported runtime and provides `tomllib` in the standard library.

## Decision

Keep CrossHair, Hypothesis, and BasedPyright optional and invoke them only through explicit commands. Preserve legacy direct CrossHair behavior when callers do not request structured verification. Run structured verification through target-isolated workers and aggregate evidence per condition without allowing a failed attempt to erase other evidence. Keep `strict-symbolic` as the structured default and make acceptance of concrete `tested` evidence explicit. Keep CrossHair's existing `--timeout` meaning as a per-condition timeout and expose a separate total-run budget.

## Consequences

The native dependency footprint remains small. Users install only the tools they select. Structured reports distinguish symbolic confirmation, concrete testing, counterexamples, unsupported cases, timeouts, and engine errors. Worker isolation improves fault containment but does not sandbox target or strategy code; users must trust it or use an appropriate external sandbox.

## Alternatives considered

- Make all verification and type-checking tools mandatory dependencies: rejected because it expands runtime installation and dependency surface.
- Change the default legacy invocation to Hypothesis or implicit fallback: rejected because it would silently alter existing CI assurance and output behavior.
- Treat Hypothesis examples as symbolic confirmation: rejected because concrete testing is evidence, not proof.

## Separate machine-readable output from the human dashboard

**Document version:** 19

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

The project emphasizes machine-readable findings, typed interfaces, and repeatable symbolic and concrete contract verification. Repository checks include pytest, Ruff, strict BasedPyright, self-scan and baseline comparison, and release artifact validation. See `README.md` and `pyproject.toml`.

## Quality Requirements Overview

| Title                                        | Category         | Measure                                                                                                                                                                                                                                       | Scenarios    |
| -------------------------------------------- | ---------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------ |
| Non-importing, fail-closed source inspection | safety           | Native scan and check parse source without importing target modules, resolve static public exports, derive canonical signatures, and report unreadable, invalid UTF-8, or invalid syntax as nonzero findings.                                 | quality-0062 |
| Explicit repository-wide baseline integrity  | integrity        | Ordinary checks report export, signature, behavior, and effects drift without changing baseline bytes; implementation-body hashes are non-blocking; accept is manual-only and sync requires explicit managed mode plus successful validation. | quality-0063 |
| Deterministic machine-readable CLI results   | interoperability | For identical repository state and configuration, repeated JSON commands return identical ordered findings and the same exit status.                                                                                                          | quality-0064 |

## Quality Scenarios

| Title                                                     | Quality          | Stimulus                                                                                          | Response measure                                                                                  |
| --------------------------------------------------------- | ---------------- | ------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------- |
| Inspect source without executing target modules           | safety           | Run scan or check when a target module has top-level code that would be observable if imported.   | Zero target modules are imported or executed during native discovery.                             |
| Detect contract drift without changing baseline snapshots | integrity        | Change a contract declaration and run check without invoking baseline accept or sync.             | At least one drift entry is reported and baseline bytes are identical before and after the check. |
| Emit deterministic machine-readable findings              | interoperability | Run the same JSON-producing command repeatedly with unchanged repository state and configuration. | Two repeated runs produce identical JSON data and the same exit status for unchanged inputs.      |

# Risks and Technical Debt

Contract syntax validation and baseline stability do not establish implementation correctness. Effects declarations are metadata; conservative AST checks are limited and do not provide complete effect inference or safety guarantees. CrossHair and Hypothesis execute analyzed code, and Hypothesis may import strategy modules and run Pydantic validators. Use trusted targets or an appropriate external sandbox; worker isolation is not security containment. A missing counterexample or passing concrete examples is not proof. See `README.md`.

## Risk Overview

| Title                                                          | Severity | Probability | Mitigation                                                                                                                                                                           | Notes                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                           |
| -------------------------------------------------------------- | -------- | ----------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Contract declarations may be mistaken for implementation proof | high     | medium      | State the limits of declaration and baseline checks in the README, contracts guide, verification guide, and security guide; keep symbolic verification explicitly separate.          | ContractLedger validates declarations and compares them with an approved baseline, but neither establishes that implementation behavior satisfies those declarations. Effect metadata remains descriptive. Conservative AST checks cover only directly evidenced facts and are not complete effect inference or a safety guarantee. Optional symbolic analysis is also not general proof.                                                                                                                                                                       |
| Execution-based verification can run untrusted target code     | high     | medium      | Run execution-based verification only on trusted targets or inside an appropriate external sandbox. Worker processes and timeouts provide fault isolation, not security containment. | CrossHair and Hypothesis execute analyzed target code. Hypothesis may also import registered strategy modules, and candidate construction may execute Pydantic validators. Untrusted targets can therefore cause side effects. Worker subprocesses and timeouts provide fault isolation and bounded execution, not a security sandbox. Use execution-based verification only on trusted targets or inside an appropriate external sandbox. Keep backend invocation explicit, retain security guidance, and do not treat worker isolation as a security control. |

# Glossary

- **Contract**: docstring declarations such as preconditions, postconditions and invariants.
- **Effects**: declared metadata describing intended effects, without enforcement.
- **Baseline**: explicitly approved repository-wide contract payload used for drift detection.
- **Drift**: an added, changed or removed approved contract relative to the baseline.

See `README.md`.

| Term              | Definition                                                                                                                                                                                                                                |
| ----------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Contract          | A documented declaration of preconditions, postconditions, exception conditions, or class invariants that ContractLedger discovers and validates syntactically.                                                                           |
| Effect            | Declared metadata about intended effects. ContractLedger validates effect names and may report limited, directly evidenced purity contradictions from the AST. It does not provide complete effect inference or enforce runtime behavior. |
| Approved baseline | The repository-wide contract payload explicitly approved for later comparison. A normal check does not update it.                                                                                                                         |
| Contract drift    | An added, changed, or removed contract difference between the current repository scan and the approved baseline.                                                                                                                          |
| Finding           | A structured report item describing a source, declaration, configuration, verification, or baseline result.                                                                                                                               |
