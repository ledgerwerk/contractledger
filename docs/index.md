# ContractLedger documentation

ContractLedger turns Python docstring contracts into a reviewable, repository-approved contract surface for developers, coding agents, and CI. It discovers declarations from source without importing target modules, validates their syntax, protects an explicitly approved repository-wide baseline, and can delegate symbolic verification to CrossHair, concrete property testing to Hypothesis, and type checking to BasedPyright.

> ContractLedger protects declared contracts. It does not prove arbitrary implementation correctness or infer complete runtime effects.

## 60-second path

```bash
python -m pip install contractledger
contractledger init
contractledger scan --summary --json
contractledger check --json
```

Review declarations before running `contractledger baseline accept`.

## Start here

- [Getting started](getting-started.md)
- [Contract language](contracts.md)
- [Contract formatting](formatting.md)
- [CLI reference](cli.md)
- [Effect-aware and incremental verification](effect-aware-verification.md)
- [Machine interface](machine-interface.md)
- [Approved baselines](baselines.md)
- [Agent workflow](agent-workflow.md)

## Documentation

```{toctree}
:maxdepth: 2
:caption: Contents

getting-started
contracts
formatting
configuration
cli
effect-aware-verification
baselines
verification
verification-migration
machine-interface
agent-workflow
security
architecture
development
release
changelog
```
