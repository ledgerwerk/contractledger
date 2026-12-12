# Verification layers

ContractLedger separates native declaration checks from optional external analysis.

## 1. ContractLedger native checks

Native discovery and `check` parse source with the AST and do not import or execute target modules. They cover:

- AST discovery of functions, classes, methods, and declarations;
- clause parsing and expression syntax validation;
- configured public-contract coverage;
- approved repository-wide baseline drift.

These checks validate declarations and approval state. They do not prove that the implementation satisfies a contract.

## 2. BasedPyright

Install the optional tools and run the external type checker:

```bash
python -m pip install 'contractledger[verify]'
contractledger typecheck PATH
```

BasedPyright runs as an external optional process. ContractLedger delegates its output and exit status; it does not translate them into a native proof result.

## 3. CrossHair

```bash
python -m pip install 'contractledger[verify]'
contractledger verify PATH
contractledger verify PATH --timeout 20
```

CrossHair executes and analyzes target Python behavior. Run it only on trusted code or inside an appropriate external sandbox. Prefer pure, self-contained targets. A counterexample is actionable evidence; the absence of a counterexample is not proof of correctness.

`verify` is deliberately separate from baseline acceptance. Symbolic analysis does not approve or update the repository's contract baseline.
