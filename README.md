# ContractLedger

> Status: 0.1.x alpha.

ContractLedger turns Python docstring contracts into a verification and approval surface for coding agents and CI. It scans source with the AST without importing target modules, records an approved contract baseline, detects contract drift, emits structured JSON, and can delegate deeper checks to CrossHair and BasedPyright.

## What it does

- Discovers functions, async functions, classes, and methods, including class invariants, without importing scanned source.
- Fails closed when a target or source cannot be inspected, decoded, or parsed.
- Parses PEP 316-style `pre:`, `post:`, `post[...]`, `raises:`, and class-level `inv:` declarations.
- Validates contract syntax, required public contracts, and configuration.
- Records reviewed contracts and effects in a repository-wide baseline. Added, changed, or removed approved contracts are drift.
- Emits stable machine-readable JSON and exit codes for CI and agents.
- Delegates optional symbolic checks to CrossHair and type checking to BasedPyright.

`Effects:` blocks are declaration metadata. ContractLedger does not infer or enforce effects in v0.1. Its baseline protects the declared contract payload, not the implementation's semantic correctness.

## Installation

Install the package for normal use:

```bash
python -m pip install contractledger
```

Install optional verification tools:

```bash
python -m pip install 'contractledger[verify]'
```

For development and release checks:

```bash
python -m pip install -e '.[dev,verify,release]'
```

The repository skill at `skills/contractledger/SKILL.md` is for agents working in this source repository. It is not installed as a skill by `pip install contractledger`.

## First-use workflow

From the repository root:

```bash
contractledger init
contractledger scan --json
contractledger check --json
```

Review discovered symbols, their contracts, and any findings before approving a baseline. Baseline acceptance is an explicit approval action that changes the repository's normative contract set. Do not run it automatically to clear a failing check or diff.

After review and approval, create the initial baseline:

```bash
contractledger baseline accept
contractledger baseline diff --json
```

The baseline is stored at `.ledger/contractledger/baseline.json`. It is repository-wide. A targeted `check PATH` still compares the repository-wide baseline, and `baseline diff` always scans the repository.

Once a baseline exists, any added, changed, or removed approved contract makes the baseline diff unclean and blocks `check`. A new baseline should be accepted only after the contract change is intentional and approved.

## Agent workflow

```bash
contractledger scan path/to/module.py --json
contractledger inspect path/to/module.py:qualname --json
contractledger check path/to/module.py --json
contractledger baseline diff --json
```

`status --json` reports public API contract coverage, validation findings, and repository baseline state. The repository's self-configuration is `.ledger/contractledger/config.toml`; it scopes the self-check to ContractLedger's core modules and requires contracts for their public symbols.

For human inspection, `contractledger view [PATH]` renders a dependency-free terminal dashboard with coverage, validation health, approved-baseline state, drift details, and findings. It is read-only, enables color only on an interactive terminal, honors `NO_COLOR`, and accepts `--width N` for narrow terminals. Baseline comparison remains repository-wide for path-scoped views. Agents and CI should continue to use structured commands such as `status --json`, `check --json`, and `baseline diff --json` rather than parsing the dashboard.

## Contract grammar

```python
def transfer(source: int, destination: int, amount: int) -> tuple[int, int]:
    """
    Transfer an amount between accounts.

    pre: amount > 0
    pre: source >= amount

    post[]: __return__[0] == source - amount
    post[]: __return__[1] == destination + amount
    post[]: sum(__return__) == source + destination

    Effects:
        pure
    """
    return source - amount, destination + amount
```

`post[]` uses CrossHair's PEP 316 semantics: empty brackets assert that the function does not mutate its arguments. Class docstrings may declare `inv:` clauses. ContractLedger validates expressions syntactically; it does not execute them during discovery or `check`.

## Effects and symbolic verification

Effects such as `pure`, `filesystem-read`, and `filesystem-write` are explicit declarations protected by the baseline. They are not inferred, enforced, or treated as proof that an implementation has no other effects.

CrossHair executes analyzed Python code. Use it only on trusted code. Prefer pure, self-contained targets. Use an external sandbox when analyzing untrusted or effectful code. A counterexample is actionable evidence; the absence of a counterexample is not proof of correctness.

Run `contractledger verify PATH` only when CrossHair is installed and the target is appropriate for symbolic execution. Run `contractledger typecheck PATH` when BasedPyright is installed.

## Commands and exit codes

```text
contractledger init
contractledger scan [PATH] [--json]
contractledger check [PATH] [--json]
contractledger inspect SYMBOL [--json]
contractledger status [PATH] [--json]
contractledger view [PATH] [--width N] [--no-color]
contractledger baseline accept
contractledger baseline diff [--json]
contractledger verify [PATH] [--timeout SECONDS]
contractledger typecheck [PATH]
contractledger capabilities [--json]
contractledger --version
```

- `0`: verification succeeded.
- `1`: source, contract, or baseline verification failed.
- `2`: command, configuration, environment, or optional-tool problem.

`baseline accept` and `baseline diff` operate on the whole repository and do not take a path argument.

## Development checks

CI runs the test suite, Ruff, strict BasedPyright, ContractLedger's own scan/check/baseline diff, and release artifact checks. To run the main checks locally:

```bash
python -m pytest
ruff check .
basedpyright contractledger
python -m contractledger scan --json
python -m contractledger check --json
python -m contractledger baseline diff --json
python -m build
twine check dist/*
```

The installed package version comes from distribution metadata. `setuptools-scm` supplies build versions and a generated `_version.py` fallback for source checkouts; users do not need to initialize or tag Git to install the package. The wheel includes `contractledger/py.typed` for typed consumers.

## Scope

ContractLedger v0.1 does not infer effects, prove that a changed contract is weaker or stronger, analyze transitive effect dependencies, provide a sandbox for CrossHair, or install the repository agent skill as a Python package resource.
