# ContractLedger agent workflow

Before editing an existing function, inspect its current contract and baseline state.
Treat an approved contract as normative unless the user explicitly requests a contract change.

After editing:

1. `contractledger check --json`
2. `contractledger baseline diff --json`
3. `contractledger verify PATH.py` when CrossHair is installed
4. `contractledger typecheck PATH.py` when BasedPyright is installed

Never modify or remove an approved contract merely to make verification pass.
A CrossHair counterexample is actionable evidence; absence of a counterexample is not proof.
`Effects:` is metadata only in this MVP.
