from __future__ import annotations

import hashlib
import json
import os
import re
import tempfile
from collections.abc import Iterable
from pathlib import Path
from typing import Any, cast

from .model import BaselineDiff, SymbolContract

BASELINE_PATH = Path(".ledger/contractledger/baseline.json")


class BaselineError(ValueError):
    """Effects:
    pure"""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


def _fingerprint(payload: dict[str, Any]) -> str:
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(raw.encode()).hexdigest()


def current_contracts(symbols: Iterable[SymbolContract]) -> dict[str, dict[str, Any]]:
    """Effects:
    pure"""
    result: dict[str, dict[str, Any]] = {}
    for symbol in symbols:
        if symbol.has_contract:
            payload = symbol.contract_payload
            result[symbol.symbol] = {
                "fingerprint": _fingerprint(payload),
                "contract": payload,
            }
    return result


def write_snapshot(root: Path, symbols: Iterable[SymbolContract]) -> Path:
    """Effects:
    filesystem-write"""
    path = root / BASELINE_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    content = (
        json.dumps(
            {"schema_version": 1, "contracts": current_contracts(symbols)},
            indent=2,
            sort_keys=True,
        )
        + "\n"
    )
    temporary_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=path.parent,
            prefix=f".{path.name}.",
            suffix=".tmp",
            delete=False,
        ) as stream:
            temporary_path = Path(stream.name)
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary_path, path)
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)
    return path


def accept(root: Path, symbols: Iterable[SymbolContract]) -> Path:
    """Effects:
    filesystem-write"""
    return write_snapshot(root, symbols)


def load(root: Path) -> dict[str, Any] | None:
    """Effects:
    filesystem-read"""
    path = root / BASELINE_PATH
    try:
        raw_data: object = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise BaselineError("invalid-baseline", f"Could not read baseline {path}: {exc}") from exc

    if not isinstance(raw_data, dict):
        raise BaselineError("invalid-baseline", "Baseline must be a JSON object")
    data = cast(dict[str, Any], raw_data)
    schema_version = data.get("schema_version")
    if type(schema_version) is not int or schema_version != 1:
        raise BaselineError(
            "unsupported-baseline-schema",
            f"Unsupported baseline schema_version: {schema_version!r}",
        )
    contracts_value: object = data.get("contracts")
    if not isinstance(contracts_value, dict):
        raise BaselineError("invalid-baseline", "Baseline contracts must be a JSON object")
    contracts = cast(dict[object, object], contracts_value)

    for symbol_value, entry_value in contracts.items():
        if not isinstance(symbol_value, str) or not isinstance(entry_value, dict):
            raise BaselineError("invalid-baseline", "Each baseline contract must be an object")
        symbol = symbol_value
        entry = cast(dict[str, Any], entry_value)
        contract_value: object = entry.get("contract")
        if not isinstance(contract_value, dict):
            raise BaselineError(
                "invalid-baseline", f"Contract payload for {symbol!r} must be an object"
            )
        contract = cast(dict[str, Any], contract_value)
        if contract.get("symbol") != symbol:
            raise BaselineError(
                "invalid-baseline",
                f"Baseline key {symbol!r} does not match its contract symbol",
            )
        fingerprint: object = entry.get("fingerprint")
        if (
            not isinstance(fingerprint, str)
            or re.fullmatch(r"[0-9a-f]{64}", fingerprint) is None
            or fingerprint != _fingerprint(contract)
        ):
            raise BaselineError(
                "baseline-fingerprint-invalid",
                f"Fingerprint for {symbol!r} is not a matching lowercase SHA-256 digest",
            )
    return data


def diff(root: Path, symbols: Iterable[SymbolContract]) -> BaselineDiff:
    """Effects:
    filesystem-read"""
    existing = load(root)
    current = current_contracts(symbols)
    if existing is None:
        return BaselineDiff(added=sorted(current))
    old = existing["contracts"]
    old_keys, new_keys = set(old), set(current)
    changed = [
        key for key in old_keys & new_keys if old[key]["fingerprint"] != current[key]["fingerprint"]
    ]
    return BaselineDiff(
        added=sorted(new_keys - old_keys),
        changed=sorted(changed),
        removed=sorted(old_keys - new_keys),
    )
