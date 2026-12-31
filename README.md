# ContractLedger

> Status: 0.1.x alpha. Requires Python 3.11 or newer.

ContractLedger turns Python docstring contracts into a reviewable, repository-approved contract surface for developers, coding agents, and CI. It discovers declarations without importing target modules, validates them, protects an explicitly approved repository-wide baseline, and offers symbolic CrossHair and concrete Hypothesis contract verification plus BasedPyright type checking. Best-effort static effect analysis, isolated runtime audit reports, conservative test-impact planning, and optional incremental execution help explain I/O and focus local iteration. Native JSON commands emit versioned machine-readable output.

## Install

```bash
python -m pip install contractledger
```

CrossHair and BasedPyright are installed with the `verify` extra; Hypothesis is installed with `verification`. Install both extras when using CrossHair-to-Hypothesis fallback:

```bash
python -m pip install 'contractledger[verify]'
python -m pip install 'contractledger[verification]'
python -m pip install 'contractledger[verify,verification]'
```

The `incremental` extra optionally installs pytest-testmon and pytest-cov for evidence-based test selection. Without compatible evidence, incremental commands fall back to a full test run:

```bash
python -m pip install 'contractledger[incremental]'
```

## 60-second quickstart

Run from the repository root. ContractLedger treats the current working directory as the project root.

```bash
contractledger init
contractledger scan --summary --json
contractledger check --json
contractledger format --check
contractledger view
```

`[baseline].mode` defaults to `"manual"`. In manual mode, review the complete contract set before accepting a baseline. Acceptance is an explicit human approval action, not an automatic way to clear a failing check:

```bash
contractledger baseline accept
contractledger baseline diff --json
```

Repositories may explicitly opt into managed synchronization:

```toml
[baseline]
mode = "managed"
```

In managed mode, run `contractledger baseline sync --json` after intentional contract changes. Sync validates source and contracts before atomically updating the generated snapshot. It refuses invalid source, invalid contracts, or a malformed baseline. It is not approval. `check` and `baseline diff` remain read-only in both modes, so CI detects drift without repairing it.

## Contract example

```python
def double(value: int) -> int:
    """Return twice a value.

    pre: value >= 0
    post: __return__ == value * 2
    """
    return value * 2
```

ContractLedger syntax-checks declarations but does not execute them during native discovery or `check`.

## Contract formatting

`contractledger format --check` checks contract expression lines without changing source. Use `contractledger format --diff` to review a proposed wrap and `contractledger format --write` only when you intend to apply it. The formatter does not change or approve baselines. See the [formatting guide](docs/formatting.md) for multiline syntax, policy resolution, and safety details.

## What it does not prove

A clean baseline means source contracts match the stored contract snapshot. In manual mode the snapshot is approved; in managed mode it is generated under repository policy. Schema 3 separates public export identity, callable signatures, behavior clauses, and effects, and uses canonical AST identity for behavior expressions. Schema-1 and schema-2 baselines remain readable with their historical expression identity, so a formatting-only rewrite can appear as drift in an older baseline. Implementation-body hashes are not blocking contracts. Static effect analysis is best-effort and based on a versioned AST registry; runtime audit observation covers only supported events and is not enforcement. Neither establishes complete effect coverage or proves purity. Incremental test selection is conservative and may fall back to the full suite, but selected tests are not proof that other tests are unaffected. Full CI remains required. CrossHair and Hypothesis execute analyzed code, so use them only on trusted targets or inside an appropriate external sandbox. A CrossHair `confirmed` result is bounded by its symbolic analysis. Hypothesis examples are reported as `tested`, not proved. Engine errors and timeouts are not contract violations.

## Verification

The legacy `verify PATH` command still delegates directly to CrossHair. Structured verification can select CrossHair, Hypothesis, fallback (`auto`), or both (`all`) and reports evidence per condition:

```bash
contractledger verify PATH --backend hypothesis --policy tested --json
contractledger verify PATH --backend auto --policy tested --json
```

The `tested` policy requires the configured number of valid examples for every required condition. It does not claim symbolic confirmation. See [Verification](docs/verification.md), [Security](docs/security.md), and the [verification migration notes](docs/verification-migration.md).

For best-effort effect reports, isolated runtime audit observation, conservative test selection, and cache invalidation details, see [Effect-aware and incremental verification](docs/effect-aware-verification.md). Incremental runs do not replace the full test suite.

## Documentation

- [Documentation home](docs/index.md)
- [Getting started](docs/getting-started.md)
- [Contract language](docs/contracts.md)
- [Effect-aware and incremental verification](docs/effect-aware-verification.md)
- [Contract formatting](docs/formatting.md)
- [Machine interface](docs/machine-interface.md)
- [Agent workflow](docs/agent-workflow.md)
- [Architecture](docs/architecture.md), generated by ArchLedger
- [Verification migration notes](docs/verification-migration.md)
- [Changelog](docs/changelog.md), generated by ReleaseLedger

The repository agent skill at [`skills/contractledger/SKILL.md`](skills/contractledger/SKILL.md) is for agents working in this source repository. It is not installed by `pip install contractledger`.

## Project

- [Source repository](https://github.com/ledgerwerk/contractledger)
- [Issues](https://github.com/ledgerwerk/contractledger/issues)
- [License](LICENSE), Apache-2.0
