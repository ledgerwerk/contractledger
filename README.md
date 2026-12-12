# ContractLedger MVP

ContractLedger turns Python docstring contracts into a small, agent-friendly verification surface.

This MVP deliberately uses a **flat package layout** (no `src/` directory) and
**dynamic versioning via `setuptools-scm`**.

## What it does

- discovers Python functions/classes with AST only (no imports);
- extracts PEP 316-style `pre:`, `post[...]`, `inv:`, and `raises:` clauses;
- extracts an optional `Effects:` block;
- validates contract expressions syntactically;
- records an approved contract baseline;
- detects changed, added, or removed approved contracts;
- emits stable JSON for coding agents;
- can delegate symbolic checking to CrossHair;
- can delegate strict type checking to BasedPyright.

## Install for development

```bash
python -m venv .venv
. .venv/bin/activate
python -m pip install -e '.[dev,verify]'
```

Initialize Git before relying on meaningful dynamic versions:

```bash
git init
git add .
git commit -m "Initial ContractLedger MVP"
git tag v0.1.0
contractledger --version
```

`setuptools-scm` writes `contractledger/_version.py` at build/install time. That file is
not committed. Without Git metadata, the configured fallback is `0.0.0`.

## Quick start

```bash
contractledger init
contractledger scan
contractledger check
contractledger baseline accept
contractledger status
```

After implementation changes:

```bash
contractledger baseline diff
contractledger check
contractledger verify
contractledger typecheck
```

For agents:

```bash
contractledger scan --json
contractledger inspect package/module.py:qualname --json
contractledger status --json
contractledger capabilities --json
```

## Contract format

```python
def transfer(source: int, destination: int, amount: int) -> tuple[int, int]:
    """
    Transfer money between accounts.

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

The `pre:`/`post[]:` syntax is intentionally compatible with CrossHair's PEP 316 mode.
`Effects:` is ContractLedger metadata in this MVP; effect inference is not implemented yet.

## Baseline policy

`contractledger baseline accept` writes:

```text
.ledger/contractledger/baseline.json
```

After that, changed or removed approved contracts are blockers for `check`.
The MVP intentionally does **not** try to prove that a changed contract is weaker or stronger.
Any approved contract change requires an explicit new `baseline accept`.

## Commands

```text
contractledger init
contractledger scan [PATH] [--json]
contractledger check [PATH] [--json]
contractledger inspect SYMBOL [--json]
contractledger status [PATH] [--json]
contractledger baseline accept [PATH]
contractledger baseline diff [PATH] [--json]
contractledger verify [PATH] [--timeout SECONDS]
contractledger typecheck [PATH]
contractledger capabilities [--json]
contractledger --version
```

## Scope of the MVP

This is intentionally small. It does not yet include transitive effect analysis,
incremental dependency invalidation, requirement links, Ledgercore-backed external mounts,
an SQLite semantic index, contract weakening analysis, or sandboxing of code executed by CrossHair.

CrossHair analyzes executable Python. Run it only on code you trust or inside an appropriate sandbox.
