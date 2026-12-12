# Security and trust boundaries

ContractLedger is not a security product. These boundaries matter when choosing what to inspect and what evidence to trust.

## Native discovery does not import target code

Native discovery and `check` read Python source and parse it with the AST. They do not import inspected modules. They fail closed when source cannot be accessed, decoded, or parsed.

## CrossHair can execute target behavior

CrossHair executes and analyzes target Python behavior. Do not run it blindly on untrusted or effectful code. Use only trusted targets or an appropriate external sandbox. A missing counterexample is not proof.

## Baselines are repository state, not signed approval

The approved baseline is reviewable repository state. Its SHA-256 fingerprints detect inconsistency between a payload and its stored fingerprint, but are not an authenticity signature. A repository reviewer must establish who approved a change.

## Effects are not enforcement

Effect declarations are metadata. They are neither inferred nor enforced and must not be treated as sandboxing or security controls.

## File access

ContractLedger scans only within the selected repository root and rejects targets resolving outside it. Command paths are rooted at the current working directory; the CLI does not search upward for a project.

## Secrets

Do not put secrets in contract declarations or baseline metadata. The baseline is intended to be committed as repository state.
