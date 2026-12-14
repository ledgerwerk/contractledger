# Getting started

Install ContractLedger from PyPI. It requires Python 3.10 or newer.

```bash
python -m pip install contractledger
```

Run commands from the repository root. The current working directory is the project root; ContractLedger does not search parent directories for a project. `init` creates `.ledger/contractledger/config.toml` if it does not exist.

## First-use flow

```bash
contractledger init
contractledger scan --summary --json
contractledger check --json
contractledger view
```

The initial `check` can succeed without an approved baseline when source and declarations validate. Review the discovered contracts before accepting the first repository-wide baseline. Acceptance is a human approval action, not an automatic repair:

```bash
contractledger baseline accept
contractledger baseline diff --json
```

After a baseline exists, added, changed, or removed contracts are drift and block `check`. `view` is for human inspection. Agents and CI should use JSON commands.

## Inspect a contract

Create a Python module such as `example.py`:

```python
def transfer(source: int, destination: int, amount: int) -> tuple[int, int]:
    """Transfer an amount between accounts.

    pre: amount > 0
    pre: source >= amount
    post[]: __return__[0] == source - amount
    post[]: __return__[1] == destination + amount
    """
    return source - amount, destination + amount
```

Then inspect the source without importing it:

```bash
contractledger scan example.py --summary --json
contractledger inspect example.py:transfer --json
contractledger check example.py --json
```

Review the complete contract set before accepting a baseline. A path-scoped `check` validates the target but still compares the repository-wide baseline. See [Contracts](contracts.md) for the supported declarations and [Baselines](baselines.md) for the approval model.
