# Effect-aware and incremental verification

ContractLedger adds best-effort effect analysis, test-impact planning, optional incremental pytest execution, runtime audit observation, and per-symbol contract-verification caching. These features complement the existing contract and baseline checks. They do not change baseline approval semantics or make selected tests a substitute for the full suite.

## Static effect analysis

Use the existing `Effects:` docstring metadata and canonical effect vocabulary from [Contract language](contracts.md). For example:

```python
from pathlib import Path


def load_text(path: Path) -> str:
    """Read text from a path.

    Effects:
        filesystem-read
    """
    return path.read_text(encoding="utf-8")


def text_length(path: Path) -> int:
    """Count characters read from a path.

    Effects:
        filesystem-read
    """
    return len(load_text(path))
```

The AST analyzer does not import target modules. It recognizes a versioned set of source patterns, builds approximate dependency edges, propagates known effects through resolved calls, and records unresolved sites separately. Reports include deterministic effect witnesses where a known rule supports them. Analysis is not sound whole-program inference. Dynamic dispatch, user-defined methods, native extensions, decorators, descriptors, imports with side effects, and other runtime behavior can escape or confuse the model. Missing declarations and unresolved calls are never equivalent to `pure`.

```bash
contractledger effects scan --json
contractledger effects check --json
contractledger effects check --strict --json
contractledger effects graph --json
```

`scan` emits an inventory without changing existing checks. `check` uses audit policy by default; `--strict` opts into strict diagnostics. `[effects].mode = "strict"` also selects strict policy for the check and runtime verification commands. `effects.require_declarations` is independently configurable and defaults to `false`. A declared effect is an upper bound, not a statement that every invocation performs that effect. Contract declarations and approved baselines are never expanded automatically.

Effect rules are keyed by an analyzer/registry version. A registry change invalidates related evidence. Human and JSON diagnostics distinguish known effects outside declarations from unresolved dependencies and missing declarations. See [Configuration](configuration.md) for the setting and [Machine interface](machine-interface.md) for JSON fields.

## Conservative test impact

Install the optional incremental tools when you want testmon selection and coverage-context evidence:

```bash
python -m pip install 'contractledger[incremental]'
```

The extra contains `pytest-testmon` and `pytest-cov`. Neither is required for ContractLedger's standard checks. `pytest-testmon` availability and compatible evidence are checked at runtime. If the plugin or usable evidence is absent, ContractLedger reports the reason and runs the full suite instead of treating an empty selection as success.

```bash
contractledger test --learn
contractledger impact --base HEAD --json
contractledger test --changed --base HEAD
contractledger test --all
```

`test --learn` performs a full-suite learning pass; `test --changed` without existing testmon data does too. When both testmon and pytest-cov are installed, learning runs a second full-suite pass to record coverage contexts because their collectors cannot safely share one coverage session. The `--learn` mode does not accept pytest selectors. `test --changed` delegates selection to testmon only when the impact planner and evidence permit it. Changes to tests or fixtures, missing or stale evidence, unresolved impacted edges, changed code with no mapped tests, or other uncertainty force a full run. `--all` bypasses testmon selection. Pytest arguments can be forwarded after `--`; explicit selectors in `--changed` are run directly without testmon selection, and selectors are rejected during `--learn`.

`impact --base REF` is read-only. Its JSON report identifies the resolved base, changed and impacted symbols, selected node IDs when evidence can support a plan, unresolved edges, evidence quality, and full-run fallback reasons. A planned test set is a conservative estimate, not proof that other tests are unaffected. The full pytest suite remains required in CI and for final assurance.

## Runtime observation

`effects verify` runs pytest in a dedicated child process with a Python audit hook. The parent CLI process is not permanently modified by the hook.

```bash
contractledger effects verify --json
contractledger effects verify --strict --json -- tests/
```

The report groups supported audit events by effect, event type, test ID, and repository-relative source location. It does not retain event arguments, file contents, or resource identifiers. Infrastructure I/O and unattributed project I/O are tracked separately. Overflow, failed pytest runs, or unattributed events make runtime evidence incomplete. Strict mode requires complete, attributable evidence and reports observed effects outside a symbol's declared upper bound.

Audit hooks observe only supported events and are not a security sandbox. They can miss native or otherwise unsupported operations, and runtime absence is not evidence of purity. Run only trusted tests. Use OS-level isolation for actual restrictions. An injected fake may exercise a pure implementation while the interface still declares an external capability; static capability and observed I/O answer different questions.

## Changed contract verification

```bash
contractledger verify --changed --base HEAD --json
```

Changed verification reuses only valid passing per-symbol reports. Cache fingerprints include the contract and source identity, dependency closure, analyzer and effect registry identity, relevant environment, tool versions, and options. Unsupported, timed-out, failed, corrupt, stale, or uncertain results are not reused as passes. If changed-symbol targeting is unresolved, verification broadens to the full selected contract set. The ordinary `contractledger verify` command remains available.

## Dogfooding snapshot

The local run used Python 3.13.17, pytest 9.2.0, pytest-cov 6.0.0, coverage 7.6.12, and pytest-testmon 2.2.0. The package smoke test used a fresh temporary wheel directory because the checkout's existing `dist/` contains multiple historical wheels.

On ContractLedger, the static graph contained 814 symbols and 5,235 edges. `effects scan` inferred 117 filesystem-read, 34 filesystem-write, and 59 process-execution effects. It also reported 618 symbols with unresolved calls. `effects check --json` returned `ok: true` with 16,637 non-blocking `CL-EFFECT-002` audit warnings. These counts describe the current best-effort rules, not complete behavior or proof of purity. Manual review confirmed source-level witnesses for Git subprocesses, CLI child execution, contract/source reads, and baseline writes. SQLite evidence-store and verification-cache accesses remain unresolved boundaries in static analysis.

`effects scan` took a 2.93 s median across four fresh processes. Graph construction took a 2.08 s median across four fresh processes. Three `contractledger test --all` runs after the final regression fixes passed 228 tests plus 55 subtests with a 10.33 s median.

A temporary two-test project measured a 0.76 s full-run median. Three `--changed` runs after an equivalent `len(value[:])` mutation selected one test and had a 1.40 s median, so selection overhead dominated this tiny suite. That selection is one conservative extra test for a behavior-preserving change. An off-by-one mutation selected and failed the same test that failed under `--all`; no failing test was missed in this single mutation comparison. A test-file change forced a full run. In this small experiment, 1 of 3 distinct change scenarios fell back; the current ContractLedger workspace delta also fell back because it includes changed tests, unmapped resources, and unresolved reachability. These results are a local baseline, not a speedup guarantee or a general correctness claim.

## Follow-up audit and evidence freshness diagnosis

A clean detached worktree at candidate `cf3112d` under Python 3.11.15 scanned 779 symbols and reported 16,316 unresolved dependency pairs. `effects check --json` returned `ok: true` with 16,316 audit-policy `CL-EFFECT-002` warnings. Representative unresolved targets include dynamic calls and ordinary library operations such as `hashlib.sha256`, `collections.defaultdict`, and `ast.parse`. These remain unknown in the conservative model; no blanket allowlist or purity inference was added. A main worktree that also scans generated, ignored Python content reported 814 symbols and 16,663 pairs, so these counts are workspace snapshots, not release thresholds.

The dashboard's 0 effects-only declarations is a separate quality-audit category, not missing public effect coverage: the public effect declaration coverage was 34/34. The static unresolved findings still describe analysis limits and are not proof that all runtime behavior is known.

In the clean worktree, evidence initially reported missing. `test --changed --base HEAD` ran the full suite twice to learn coverage, then `status` reported fresh evidence. `test --learn` also completed its full learning passes. Switching that evidence to a different Python/pytest environment made `status` report stale reasons; with pytest-testmon unavailable in that environment, `test --changed` safely fell back to the full suite and refreshed evidence. The main worktree's stale evidence similarly reflected environment and source-graph changes. Relearn after the final supported-environment changes; do not treat the old evidence as fresh or force a partial selection.

No specific effect-analysis or incremental-selection defect was reproduced, so no targeted code regression fix or suppression is justified by these counts.

## Local artifacts and troubleshooting

Generated artifacts are disposable and ignored by Git:

- `.testmondata` is testmon's local selection state.
- `.ledger/contractledger/evidence.sqlite3` stores test outcomes and coverage-context mappings.
- `.ledger/contractledger/verification.sqlite3` stores passing contract-verification reports.
- `.ledger/contractledger/runs/` stores temporary manifests and runtime reports.

A missing or stale artifact does not alter source contracts or the approved baseline. Relearn with `contractledger test --learn` after reviewing the fallback reason. If testmon is unavailable, use `contractledger test --all`; do not install dependencies implicitly. If `impact` requires a full run, inspect its fallback reasons rather than overriding the planner.

A small runnable source example is in [`examples/effect_aware/app.py`](../examples/effect_aware/app.py). Its corresponding tests are in [`examples/effect_aware/tests/test_app.py`](../examples/effect_aware/tests/test_app.py).

Run the example test from the repository root with:

```bash
python -m pytest -q examples/effect_aware/tests/test_app.py
```
