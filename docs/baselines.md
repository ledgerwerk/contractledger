# Approved baselines

The baseline is ContractLedger's central approval mechanism. It records the repository-wide set of approved contract declarations. It does not approve implementation behavior.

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

The file `.ledger/contractledger/baseline.json` has schema version 1. Its high-level shape is:

```json
{
  "schema_version": 1,
  "contracts": {
    "path.py:qualname": {
      "fingerprint": "<sha256>",
      "contract": {
        "symbol": "path.py:qualname",
        "clauses": [],
        "effects": []
      }
    }
  }
}
```

Do not hand-edit this file. ContractLedger checks each fingerprint against its stored contract payload and fails closed on malformed or inconsistent data.

## Integrity and trust

The SHA-256 fingerprint is consistency/integrity metadata, not an authenticity signature. Repository and Git review remain the trust boundary. Someone able to rewrite both the payload and fingerprint can create a self-consistent malicious baseline. The baseline does not attest who approved it.

## Atomic replacement

ContractLedger writes a sibling temporary file, flushes and fsyncs the file, then uses `os.replace` to replace the baseline. This provides atomic replacement visibility. It is not a guarantee of full crash durability across every filesystem because the parent directory is not fsynced.

## Declaration boundary

The fingerprint protects the declaration payload, not implementation semantics. An implementation can change while its declarations remain unchanged and the baseline stays clean. A clean baseline therefore does not prove correctness.
