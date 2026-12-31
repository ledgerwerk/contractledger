from __future__ import annotations

import ast
import hashlib
import json
import os
import re
import tempfile
from collections.abc import Iterable
from pathlib import Path
from typing import Any, cast

from .config import Config, load_config
from .model import BaselineDiff, ExportContract, SymbolContract
from .signatures import _canonical_identity  # pyright: ignore[reportPrivateUsage]

BASELINE_PATH = Path(".ledger/contractledger/baseline.json")


class BaselineError(ValueError):
    """inv: bool(self.code) and bool(self.args) and bool(self.args[0])

    Effects:
    pure"""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


def _fingerprint(payload: object) -> str:
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(raw.encode()).hexdigest()


def current_contracts(symbols: Iterable[SymbolContract]) -> dict[str, dict[str, Any]]:
    """Build the schema-1 contract payload map.

    post[]: all(entry["contract"]["symbol"] == symbol for symbol, entry in __return__.items())
    Effects:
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


def _component(payload: object) -> dict[str, Any]:
    return {"fingerprint": _fingerprint(payload), "payload": payload}


_EXPRESSION_FIELDS = frozenset(
    {"expression", "annotation", "default", "return_annotation", "decorators"}
)


def _canonical_payload(value: object, *, expressions: bool = False) -> object:
    if isinstance(value, str):
        return _canonical_identity(value) if expressions else value
    if isinstance(value, list):
        return [
            _canonical_payload(item, expressions=expressions)
            for item in cast("list[object]", value)
        ]
    if isinstance(value, dict):
        return {
            key: _canonical_payload(item, expressions=expressions or key in _EXPRESSION_FIELDS)
            for key, item in cast("dict[object, object]", value).items()
        }
    return value


def _source_identity(expression: str) -> str:
    try:
        tree = ast.parse(expression, mode="eval")
    except SyntaxError:
        return expression
    return _canonical_identity(ast.dump(tree, include_attributes=False))


def current_snapshot(
    symbols: Iterable[SymbolContract],
    exports: Iterable[ExportContract],
    config: Config,
) -> dict[str, Any]:
    """Build the schema-2 baseline categories for the configured public mode.

    post[]: (
        __return__["schema_version"] == 2 and __return__["mode"] == config.public_mode and
        __return__["protect_signatures"] == config.protect_signatures
    )
    Effects:
    pure"""  # noqa: E501
    return _current_snapshot(symbols, exports, config, schema_version=2)


def _current_snapshot(
    symbols: Iterable[SymbolContract],
    exports: Iterable[ExportContract],
    config: Config,
    *,
    schema_version: int = 3,
) -> dict[str, Any]:
    if schema_version not in (2, 3):
        raise ValueError(f"Unsupported snapshot schema_version: {schema_version}")
    symbol_list = tuple(symbols)
    symbol_by_id = {symbol.symbol: symbol for symbol in symbol_list}
    records: dict[str, dict[str, Any]] = {}

    def add_record(identity: str, definition_id: str, definition: SymbolContract | None) -> None:
        signature = (
            definition.signature.to_dict()
            if (
                config.protect_signatures
                and definition is not None
                and definition.signature is not None
            )
            else None
        )
        clauses = (
            [
                {
                    "kind": clause.kind,
                    "expression": (
                        clause.expression
                        if schema_version == 2
                        else _source_identity(clause.expression)
                    ),
                }
                for clause in definition.clauses
            ]
            if definition is not None
            else []
        )
        effects = list(definition.effects) if definition is not None else []
        records[identity] = {
            "definition": definition_id,
            "signature": _component(signature) if signature is not None else None,
            "behavior": _component(clauses),
            "effects": _component(effects),
        }

    if config.public_mode == "exports":
        for export in exports:
            add_record(export.symbol, export.definition, symbol_by_id.get(export.definition))
    else:
        for symbol in symbol_list:
            if symbol.has_declaration or (config.protect_signatures and symbol.is_public):
                add_record(symbol.symbol, symbol.symbol, symbol)

    return {
        "schema_version": schema_version,
        "mode": config.public_mode,
        "protect_signatures": config.protect_signatures,
        "symbols": records,
    }


def write_snapshot(
    root: Path,
    symbols: Iterable[SymbolContract],
    config: Config | None = None,
    exports: Iterable[ExportContract] = (),
) -> Path:
    """Write a deterministic schema-3 snapshot atomically.

    post[]: __return__ == root / BASELINE_PATH and __return__.is_file()
    Effects:
    filesystem-read
    filesystem-write"""
    if config is None:
        config = load_config(root)
    path = root / BASELINE_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    content = (
        json.dumps(
            _current_snapshot(symbols, exports, config, schema_version=3),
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


def accept(
    root: Path,
    symbols: Iterable[SymbolContract],
    config: Config | None = None,
    exports: Iterable[ExportContract] = (),
) -> Path:
    """post[]: __return__ == root / BASELINE_PATH and __return__.is_file()

    Effects:
    filesystem-read
    filesystem-write"""
    return write_snapshot(root, symbols, config, exports)


def _invalid(message: str) -> BaselineError:
    return BaselineError("invalid-baseline", message)


def _validate_component(
    value: object,
    *,
    symbol: str,
    category: str,
    expected_payload: type,
    optional: bool = False,
) -> None:
    if optional and value is None:
        return
    if not isinstance(value, dict):
        raise _invalid(f"{category} payload for {symbol!r} must be an object")
    component = cast(dict[str, Any], value)
    payload: object = component.get("payload")
    fingerprint: object = component.get("fingerprint")
    if not isinstance(payload, expected_payload):
        raise _invalid(f"{category} data for {symbol!r} has an invalid payload")
    if (
        not isinstance(fingerprint, str)
        or re.fullmatch(r"[0-9a-f]{64}", fingerprint) is None
        or fingerprint != _fingerprint(payload)
    ):
        raise BaselineError(
            "baseline-fingerprint-invalid",
            f"Fingerprint for {category} of {symbol!r} is not a matching lowercase SHA-256 digest",
        )


def _load_schema1(data: dict[str, Any]) -> None:
    contracts_value: object = data.get("contracts")
    if not isinstance(contracts_value, dict):
        raise _invalid("Baseline contracts must be a JSON object")
    contracts = cast(dict[object, object], contracts_value)

    for symbol_value, entry_value in contracts.items():
        if not isinstance(symbol_value, str) or not isinstance(entry_value, dict):
            raise _invalid("Each baseline contract must be an object")
        symbol = symbol_value
        entry = cast(dict[str, Any], entry_value)
        contract_value: object = entry.get("contract")
        if not isinstance(contract_value, dict):
            raise _invalid(f"Contract payload for {symbol!r} must be an object")
        contract = cast(dict[str, Any], contract_value)
        if contract.get("symbol") != symbol:
            raise _invalid(f"Baseline key {symbol!r} does not match its contract symbol")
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


def _load_schema2(data: dict[str, Any]) -> None:
    mode: object = data.get("mode")
    if mode not in ("names", "exports"):
        raise _invalid("Baseline mode must be either 'names' or 'exports'")
    if not isinstance(data.get("protect_signatures"), bool):
        raise _invalid("Baseline protect_signatures must be a boolean")
    symbols_value: object = data.get("symbols")
    if not isinstance(symbols_value, dict):
        raise _invalid("Baseline symbols must be a JSON object")
    symbols = cast(dict[object, object], symbols_value)
    for identity_value, entry_value in symbols.items():
        if not isinstance(identity_value, str) or not isinstance(entry_value, dict):
            raise _invalid("Each baseline symbol must be an object")
        identity = identity_value
        entry = cast(dict[str, Any], entry_value)
        if "signature" not in entry:
            raise _invalid(f"Signature data for {identity!r} is missing")
        if not isinstance(entry.get("definition"), str):
            raise _invalid(f"Definition for {identity!r} must be a string")
        _validate_component(
            entry.get("signature"),
            symbol=identity,
            category="signature",
            expected_payload=dict,
            optional=True,
        )
        _validate_component(
            entry.get("behavior"),
            symbol=identity,
            category="behavior",
            expected_payload=list,
        )
        _validate_component(
            entry.get("effects"),
            symbol=identity,
            category="effects",
            expected_payload=list,
        )


def _load_schema3(data: dict[str, Any]) -> None:
    _load_schema2(data)
    symbols = cast(dict[str, Any], data["symbols"])
    for identity, entry_value in symbols.items():
        entry = cast(dict[str, Any], entry_value)
        behavior = cast(dict[str, Any], entry["behavior"])
        clauses = cast(list[object], behavior["payload"])
        for clause_value in clauses:
            if not isinstance(clause_value, dict):
                raise _invalid(f"Behavior clause for {identity!r} must be an object")
            clause = cast(dict[str, object], clause_value)
            if not isinstance(clause.get("kind"), str) or not isinstance(
                clause.get("expression"), str
            ):
                raise _invalid(
                    f"Behavior clause for {identity!r} must include string kind and expression"
                )


def load(root: Path) -> dict[str, Any] | None:
    """Read and validate a schema-1 or schema-2 baseline.

    post[]: __return__ is None or __return__["schema_version"] in (1, 2)
    Effects:
    filesystem-read"""
    baseline = _load_supported(root)
    if baseline is not None and baseline["schema_version"] == 3:
        raise BaselineError(
            "unsupported-baseline-schema",
            "Unsupported baseline schema_version: 3",
        )
    return baseline


def _load_supported(root: Path) -> dict[str, Any] | None:
    path = root / BASELINE_PATH
    try:
        raw_data: object = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise BaselineError("invalid-baseline", f"Could not read baseline {path}: {exc}") from exc

    if not isinstance(raw_data, dict):
        raise _invalid("Baseline must be a JSON object")
    data = cast(dict[str, Any], raw_data)
    schema_version = data.get("schema_version")
    if type(schema_version) is not int or schema_version not in (1, 2, 3):
        raise BaselineError(
            "unsupported-baseline-schema",
            f"Unsupported baseline schema_version: {schema_version!r}",
        )
    if schema_version == 1:
        _load_schema1(data)
    elif schema_version == 2:
        _load_schema2(data)
    else:
        _load_schema3(data)
    return data


def _legacy_diff(
    existing: dict[str, Any],
    symbols: Iterable[SymbolContract],
    config: Config,
) -> BaselineDiff:
    old = existing["contracts"]
    current = current_contracts(symbols)
    old_keys, new_keys = set(old), set(current)
    changed = [
        key for key in old_keys & new_keys if old[key]["fingerprint"] != current[key]["fingerprint"]
    ]
    return BaselineDiff(
        added=sorted(new_keys - old_keys),
        changed=sorted(changed),
        removed=sorted(old_keys - new_keys),
        mode_changed=config.public_mode == "exports",
        signature_protection_changed=config.protect_signatures,
    )


def _snapshot_diff(existing: dict[str, Any], current: dict[str, Any]) -> BaselineDiff:
    old: dict[str, Any] = existing["symbols"]
    new: dict[str, Any] = current["symbols"]
    old_keys, new_keys = set(old), set(new)
    mode_changed = existing["mode"] != current["mode"]
    protection_changed = existing["protect_signatures"] != current["protect_signatures"]
    is_export_surface = existing["mode"] == "exports" and current["mode"] == "exports"
    canonical_identity = existing["schema_version"] == 3
    api_added = sorted(new_keys - old_keys) if is_export_surface else []
    api_removed = sorted(old_keys - new_keys) if is_export_surface else []
    api_retargeted: list[str] = []
    signature_changed: list[str] = []
    behavior_changed: list[str] = []
    effects_changed: list[str] = []

    for identity in old_keys & new_keys:
        if is_export_surface and old[identity]["definition"] != new[identity]["definition"]:
            api_retargeted.append(identity)
        for category, changed_symbols in (
            ("signature", signature_changed),
            ("behavior", behavior_changed),
            ("effects", effects_changed),
        ):
            old_component = old[identity][category]
            new_component = new[identity][category]
            if category == "signature" and protection_changed:
                if old_component is not None or new_component is not None:
                    changed_symbols.append(identity)
            elif (old_component is None) != (new_component is None):
                changed_symbols.append(identity)
            elif old_component is not None and new_component is not None:
                if canonical_identity:
                    old_fingerprint = _fingerprint(_canonical_payload(old_component["payload"]))
                    new_fingerprint = _fingerprint(_canonical_payload(new_component["payload"]))
                else:
                    old_fingerprint = old_component["fingerprint"]
                    new_fingerprint = new_component["fingerprint"]
                if old_fingerprint != new_fingerprint:
                    changed_symbols.append(identity)

    changed = sorted(set(api_retargeted + signature_changed + behavior_changed + effects_changed))
    added = sorted(new_keys - old_keys)
    removed = sorted(old_keys - new_keys)
    return BaselineDiff(
        added=added,
        changed=changed,
        removed=removed,
        api_added=api_added,
        api_removed=api_removed,
        api_retargeted=sorted(api_retargeted),
        signature_changed=sorted(signature_changed),
        behavior_changed=sorted(behavior_changed),
        effects_changed=sorted(effects_changed),
        mode_changed=mode_changed,
        signature_protection_changed=protection_changed,
    )


def diff(
    root: Path,
    symbols: Iterable[SymbolContract],
    config: Config | None = None,
    exports: Iterable[ExportContract] = (),
) -> BaselineDiff:
    """Compare current contracts with either supported baseline schema.

    post[]: (
        __return__.added == sorted(__return__.added) and __return__.changed ==
        sorted(__return__.changed) and __return__.removed == sorted(__return__.removed) and
        __return__.api_added == sorted(__return__.api_added) and __return__.api_removed ==
        sorted(__return__.api_removed) and __return__.api_retargeted ==
        sorted(__return__.api_retargeted) and __return__.signature_changed ==
        sorted(__return__.signature_changed) and __return__.behavior_changed ==
        sorted(__return__.behavior_changed) and __return__.effects_changed ==
        sorted(__return__.effects_changed)
    )
    Effects:
    filesystem-read"""  # noqa: E501
    if config is None:
        config = load_config(root)
    existing = _load_supported(root)
    symbol_list = tuple(symbols)
    export_list = tuple(exports)
    if existing is None:
        snapshot = _current_snapshot(symbol_list, export_list, config, schema_version=3)
        keys = sorted(snapshot["symbols"])
        api_added = keys if config.public_mode == "exports" else []
        return BaselineDiff(added=keys, api_added=api_added)
    if existing["schema_version"] == 1:
        return _legacy_diff(existing, symbol_list, config)
    if existing["schema_version"] == 2:
        current = current_snapshot(symbol_list, export_list, config)
    else:
        current = _current_snapshot(symbol_list, export_list, config, schema_version=3)
    return _snapshot_diff(existing, current)
