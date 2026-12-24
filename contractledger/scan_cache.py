from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import cast

from .config import Config
from .effects import PurityFacts
from .exports import ImportTarget, ModuleExports
from .model import Clause, SymbolContract, _SourceSpan  # pyright: ignore[reportPrivateUsage]
from .signatures import CallableKind, CallableSignature, ParameterKind, SignatureParameter

CACHE_SCHEMA_VERSION = 1
PARSER_SCHEMA_VERSION = 3
CACHE_PATH = Path(".ledger/contractledger-cache/scan-cache.json")


@dataclass(frozen=True)
class CachedFile:
    symbols: tuple[SymbolContract, ...]
    surface: ModuleExports | None


def _mapping(value: object) -> dict[str, object]:
    if not isinstance(value, dict):
        raise ValueError("cached value must be an object")
    return cast(dict[str, object], value)


def _string(data: dict[str, object], key: str) -> str:
    value = data.get(key)
    if not isinstance(value, str):
        raise ValueError(f"cached {key} must be a string")
    return value


def _optional_string(data: dict[str, object], key: str) -> str | None:
    value = data.get(key)
    if value is not None and not isinstance(value, str):
        raise ValueError(f"cached {key} must be a string or null")
    return value


def _integer(data: dict[str, object], key: str) -> int:
    value = data.get(key)
    if type(value) is not int:
        raise ValueError(f"cached {key} must be an integer")
    return value


def _span(value: object) -> _SourceSpan | None:
    if value is None:
        return None
    data = _mapping(value)
    return _SourceSpan(
        start_line=_integer(data, "start_line"),
        start_column=_integer(data, "start_column"),
        end_line=_integer(data, "end_line"),
        end_column=_integer(data, "end_column"),
    )


def _boolean(data: dict[str, object], key: str) -> bool:
    value = data.get(key)
    if type(value) is not bool:
        raise ValueError(f"cached {key} must be a boolean")
    return value


def _string_list(value: object) -> tuple[str, ...]:
    if not isinstance(value, list):
        raise ValueError("cached value must be a list of strings")
    strings: list[str] = []
    for item in cast(list[object], value):
        if not isinstance(item, str):
            raise ValueError("cached value must be a list of strings")
        strings.append(item)
    return tuple(strings)


def _signature(value: object) -> CallableSignature | None:
    if value is None:
        return None
    data = _mapping(value)
    raw_parameters = data.get("parameters")
    if not isinstance(raw_parameters, list):
        raise ValueError("cached signature parameters must be a list")
    parameters = tuple(
        SignatureParameter(
            name=_string(parameter, "name"),
            kind=cast(ParameterKind, _string(parameter, "kind")),
            annotation=_optional_string(parameter, "annotation"),
            default=_optional_string(parameter, "default"),
        )
        for parameter in (_mapping(item) for item in cast(list[object], raw_parameters))
    )
    return CallableSignature(
        kind=cast(CallableKind, _string(data, "kind")),
        parameters=parameters,
        return_annotation=_optional_string(data, "return_annotation"),
        decorators=_string_list(data.get("decorators")),
    )


def _purity_facts(value: object) -> PurityFacts | None:
    if value is None:
        return None
    data = _mapping(value)
    return PurityFacts(
        mutates_self=_boolean(data, "mutates_self"),
        writes_global=_boolean(data, "writes_global"),
        known_effectful_calls=_string_list(data.get("known_effectful_calls")),
    )


def _symbol(value: object) -> SymbolContract:
    data = _mapping(value)
    raw_clauses = data.get("clauses")
    if not isinstance(raw_clauses, list):
        raise ValueError("cached clauses must be a list")
    clauses = tuple(
        Clause(
            kind=_string(clause, "kind"),
            expression=_string(clause, "expression"),
            raw=_string(clause, "raw"),
            docstring_span=_span(clause.get("docstring_span")),
            source_span=_span(clause.get("source_span")),
        )
        for clause in (_mapping(item) for item in cast(list[object], raw_clauses))
    )
    return SymbolContract(
        symbol=_string(data, "symbol"),
        path=_string(data, "path"),
        qualname=_string(data, "qualname"),
        lineno=_integer(data, "lineno"),
        end_lineno=_integer(data, "end_lineno"),
        kind=_string(data, "kind"),
        is_public=_boolean(data, "is_public"),
        parameters=_string_list(data.get("parameters")),
        annotated_parameters=_string_list(data.get("annotated_parameters")),
        return_annotated=_boolean(data, "return_annotated"),
        clauses=clauses,
        effects=_string_list(data.get("effects")),
        signature=_signature(data.get("signature")),
        purity_facts=_purity_facts(data.get("purity_facts")),
        docstring_present=_boolean(data, "docstring_present"),
        source_hash=_string(data, "source_hash"),
        effects_span=_span(data.get("effects_span")),
    )


def _surface(value: object) -> ModuleExports | None:
    if value is None:
        return None
    data = _mapping(value)
    raw_all_names = data.get("all_names")
    all_names = None if raw_all_names is None else _string_list(raw_all_names)
    raw_imports = _mapping(data.get("imports"))
    imports: dict[str, ImportTarget] = {}
    for name, raw_target in raw_imports.items():
        target = _mapping(raw_target)
        imports[name] = ImportTarget(
            module=_string(target, "module"),
            name=_optional_string(target, "name"),
        )
    return ModuleExports(
        module=_string(data, "module"),
        all_names=all_names,
        has_all=_boolean(data, "has_all"),
        imports=imports,
        local_names=frozenset(_string_list(data.get("local_names"))),
    )


def _surface_data(surface: ModuleExports | None) -> dict[str, object] | None:
    if surface is None:
        return None
    return {
        "module": surface.module,
        "all_names": None if surface.all_names is None else list(surface.all_names),
        "has_all": surface.has_all,
        "imports": {
            name: {"module": target.module, "name": target.name}
            for name, target in surface.imports.items()
        },
        "local_names": sorted(surface.local_names),
    }


def _payload_hash(symbols: object, surface: object) -> str:
    payload = json.dumps(
        {"symbols": symbols, "surface": surface}, sort_keys=True, separators=(",", ":")
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


class ScanCache:
    def __init__(self, root: Path, config: Config) -> None:
        self.path = root / CACHE_PATH
        config_json = json.dumps(asdict(config), sort_keys=True)
        self.config_key = hashlib.sha256(config_json.encode("utf-8")).hexdigest()
        self.entries: dict[str, object] = {}
        self._load()

    def _load(self) -> None:
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError):
            return
        try:
            data = _mapping(raw)
            if (
                data.get("schema_version") != CACHE_SCHEMA_VERSION
                or data.get("parser_schema_version") != PARSER_SCHEMA_VERSION
                or data.get("config_key") != self.config_key
            ):
                return
            self.entries = _mapping(data.get("entries"))
        except (TypeError, ValueError):
            self.entries = {}

    def _key(self, relpath: str, content_hash: str) -> str:
        payload = json.dumps(
            [CACHE_SCHEMA_VERSION, PARSER_SCHEMA_VERSION, self.config_key, relpath, content_hash],
            separators=(",", ":"),
        )
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()

    def get(self, relpath: str, content_hash: str) -> CachedFile | None:
        key = self._key(relpath, content_hash)
        raw = self.entries.get(key)
        if raw is None:
            return None
        try:
            data = _mapping(raw)
            if data.get("path") != relpath or data.get("content_hash") != content_hash:
                raise ValueError("cached file identity does not match")
            raw_symbols = data.get("symbols")
            if not isinstance(raw_symbols, list):
                raise ValueError("cached symbols must be a list")
            raw_surface = data.get("surface")
            expected_payload_hash = _payload_hash(cast(list[object], raw_symbols), raw_surface)
            if data.get("payload_hash") != expected_payload_hash:
                raise ValueError("cached file payload checksum does not match")
            return CachedFile(
                symbols=tuple(_symbol(item) for item in cast(list[object], raw_symbols)),
                surface=_surface(raw_surface),
            )
        except (AttributeError, KeyError, TypeError, ValueError):
            self.entries.pop(key, None)
            return None

    def set(
        self,
        relpath: str,
        content_hash: str,
        symbols: tuple[SymbolContract, ...],
        surface: ModuleExports | None,
    ) -> None:
        self.invalidate_path(relpath)
        key = self._key(relpath, content_hash)
        symbols_data: list[dict[str, object]] = [
            cast(dict[str, object], symbol.to_dict()) for symbol in symbols
        ]
        surface_data = _surface_data(surface)
        self.entries[key] = {
            "path": relpath,
            "content_hash": content_hash,
            "symbols": symbols_data,
            "surface": surface_data,
            "payload_hash": _payload_hash(symbols_data, surface_data),
        }

    def invalidate_path(self, relpath: str) -> None:
        for key, value in tuple(self.entries.items()):
            try:
                path = _string(_mapping(value), "path")
            except (TypeError, ValueError):
                self.entries.pop(key, None)
                continue
            if path == relpath:
                self.entries.pop(key, None)

    def prune(self, active_paths: set[str], scope: str, target_is_file: bool) -> None:
        for key, value in tuple(self.entries.items()):
            try:
                relpath = _string(_mapping(value), "path")
            except (TypeError, ValueError):
                self.entries.pop(key, None)
                continue
            in_scope = (
                scope in ("", ".")
                or relpath == scope
                or (not target_is_file and relpath.startswith(scope.rstrip("/") + "/"))
            )
            if in_scope and relpath not in active_paths:
                self.entries.pop(key, None)

    def save(self) -> None:
        temporary = self.path.with_name(f"{self.path.name}.tmp")
        document = {
            "schema_version": CACHE_SCHEMA_VERSION,
            "parser_schema_version": PARSER_SCHEMA_VERSION,
            "config_key": self.config_key,
            "entries": self.entries,
        }
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            temporary.write_text(
                json.dumps(document, indent=2, sort_keys=True) + "\n", encoding="utf-8"
            )
            temporary.replace(self.path)
        except OSError:
            try:
                temporary.unlink()
            except OSError:
                pass
