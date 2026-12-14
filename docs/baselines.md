# Approved baselines

The baseline is ContractLedger's central approval mechanism. It records the repository-wide public contract surface, including export identities, configured callable signatures, behavior clauses, and effects declarations. It does not approve implementation behavior.

## Lifecycle

1. Scan and validate declarations.
2. A human reviews the complete contract set.
3. `contractledger baseline accept` records the approved repository-wide payload.
4. Subsequent checks compare the complete repository contract set.
5. Added, changed, and removed contracts are drift.

Never accept a baseline automatically merely to make a failing check green.

## Repository scope

Baseline acceptance and `baseline diff` always cover the repository. A path-scoped `check PATH` still compares the full repository baseline. This prevents an unrelated approved contract change from being hidden by checking only a narrow path.

## Stored data

The file `.ledger/contractledger/baseline.json` uses schema version 2:

```json
{
  "schema_version": 2,
  "mode": "names",
  "protect_signatures": false,
  "symbols": {
    "path.py:transfer": {
      "definition": "path.py:transfer",
      "signature": null,
      "behavior": {
        "fingerprint": "<sha256>",
        "payload": [{ "kind": "post", "expression": "__return__ >= 0" }]
      },
      "effects": {
        "fingerprint": "<sha256>",
        "payload": ["pure"]
      }
    }
  }
}
```

Each record is keyed by its public identity. In export mode that identity is the exported module/name, while `definition` records the resolved source declaration. Signature protection is optional and separately fingerprinted. Behavior clauses and effects have independent fingerprints. Implementation-body hashes are not blocking baseline contracts.

Do not hand-edit this file. ContractLedger checks each fingerprint against its stored payload and fails closed on malformed or inconsistent data.

## Schema-1 compatibility and migration

Schema-1 baselines remain readable and can still be compared. They contain no signature or export-identity guarantees, so ContractLedger does not silently assign those protections during migration. `baseline diff` reports the compatibility comparison without rewriting the file.

To write schema 2, use `baseline accept` in manual mode only after a human has reviewed and approved the contract surface. In managed mode, `baseline sync --json` writes the current schema-2 snapshot after successful validation. Both paths remain repository-wide. Check `protect_signatures` and the selected public mode before treating the new snapshot as an approval.

## Integrity and trust

The SHA-256 fingerprint is consistency/integrity metadata, not an authenticity signature. Repository and Git review remain the trust boundary. Someone able to rewrite both the payload and fingerprint can create a self-consistent malicious baseline. The baseline does not attest who approved it.

## Atomic replacement

ContractLedger writes a sibling temporary file, flushes and fsyncs the file, then uses `os.replace` to replace the baseline. This provides atomic replacement visibility. It is not a guarantee of full crash durability across every filesystem because the parent directory is not fsynced.

## Declaration boundary

The fingerprint protects the declaration payload, not implementation semantics. An implementation can change while its declarations remain unchanged and the baseline stays clean. A clean baseline therefore does not prove correctness.
