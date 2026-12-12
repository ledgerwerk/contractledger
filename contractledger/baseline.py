from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from .model import BaselineDiff, SymbolContract

BASELINE_PATH = Path(".ledger/contractledger/baseline.json")


def _fingerprint(payload: dict[str, Any]) -> str:
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(raw.encode()).hexdigest()


def current_contracts(symbols: list[SymbolContract]) -> dict[str, dict[str, Any]]:
    result = {}
    for symbol in symbols:
        if symbol.has_contract:
            payload = symbol.contract_payload
            result[symbol.symbol] = {
                "fingerprint": _fingerprint(payload),
                "contract": payload,
            }
    return result


def accept(root: Path, symbols: list[SymbolContract]) -> Path:
    path = root / BASELINE_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(
            {"schema_version": 1, "contracts": current_contracts(symbols)},
            indent=2,
            sort_keys=True,
        )
        + "\n",
        encoding="utf-8",
    )
    return path


def load(root: Path) -> dict[str, Any] | None:
    path = root / BASELINE_PATH
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def diff(root: Path, symbols: list[SymbolContract]) -> BaselineDiff:
    existing = load(root)
    current = current_contracts(symbols)
    if existing is None:
        return BaselineDiff(added=sorted(current))
    old = existing.get("contracts", {})
    old_keys, new_keys = set(old), set(current)
    changed = [
        key
        for key in old_keys & new_keys
        if old[key].get("fingerprint") != current[key].get("fingerprint")
    ]
    return BaselineDiff(
        added=sorted(new_keys - old_keys),
        changed=sorted(changed),
        removed=sorted(old_keys - new_keys),
    )
