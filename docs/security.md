# Security and trust boundaries

ContractLedger is not a security product. These boundaries matter when choosing what to inspect and what evidence to trust.

## Native discovery does not import target code

Native discovery and `check` read Python source and parse it with the AST. They do not import inspected modules. They fail closed when source cannot be accessed, decoded, or parsed.

## Verification executes trusted code

CrossHair and Hypothesis execute analyzed target behavior. Hypothesis also imports any registered strategy modules, and normal Pydantic construction runs validators. Do not run execution-based verification on untrusted code. Use trusted targets or an appropriate external sandbox.

CrossHair and Hypothesis workers isolate verifier failures and bound execution time, but these controls are for reliability, not security. A worker can still access files, environment variables, network resources, and other capabilities available to its process. Timeouts and subprocess boundaries do not prevent side effects or contain malicious code.

A counterexample is evidence to investigate. A missing counterexample, a `confirmed` CrossHair result, or passing concrete Hypothesis examples is not a general proof of correctness. Hypothesis results are `tested`, not `confirmed`.

## Baselines are repository state, not signed approval

The approved baseline is reviewable repository state. Its SHA-256 fingerprints detect inconsistency between a payload and its stored fingerprint, but are not an authenticity signature. A repository reviewer must establish who approved a change.

## Effects are not enforcement

Effect declarations are metadata. They are neither inferred nor enforced and must not be treated as sandboxing or security controls. The `pure-only` verifier selection is based on this metadata and does not establish safety.

## File access

ContractLedger scans only within the selected repository root and rejects targets resolving outside it. Command paths are rooted at the current working directory; the CLI does not search upward for a project.

## Secrets

Do not put secrets in contract declarations or baseline metadata. The baseline is intended to be committed as repository state.
