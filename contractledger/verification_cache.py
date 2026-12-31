from __future__ import annotations

import hashlib
import json
import os
import platform
import sqlite3
import sys
import time
from collections import defaultdict, deque
from contextlib import closing
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from typing import Any, cast

from .analysis import ANALYZER_SCHEMA, AnalysisGraph, DependencyEdge, SymbolRecord
from .model import SymbolContract
from .verification import summarize_conditions, verify_symbols

_CACHE_SCHEMA = 1


def _json_object(value: object) -> dict[str, Any] | None:
    if not isinstance(value, dict):
        return None
    typed_value = cast(dict[object, object], value)
    if all(isinstance(key, str) for key in typed_value):
        return cast(dict[str, Any], typed_value)
    return None


def _digest(value: object) -> str:
    serialized = json.dumps(value, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(serialized.encode()).hexdigest()


def _tool_versions() -> dict[str, str]:
    versions: dict[str, str] = {}
    for distribution in ("crosshair-tool", "hypothesis"):
        try:
            versions[distribution] = version(distribution)
        except PackageNotFoundError:
            versions[distribution] = "unavailable"
    return versions


def _environment_fingerprint() -> dict[str, str]:
    return {
        key: hashlib.sha256(os.environ[key].encode()).hexdigest()
        for key in sorted(os.environ)
        if key in {"PYTHONPATH", "PYTHONHASHSEED"}
        or key.startswith("HYPOTHESIS_")
        or key.startswith("CROSSHAIR_")
    }


def _dependency_payload(graph: AnalysisGraph, symbol: SymbolContract) -> dict[str, object]:
    records = {record.id.value: record for record in graph.symbols}
    by_source: dict[tuple[str, str], list[SymbolRecord]] = defaultdict(list)
    for record in graph.symbols:
        by_source[(record.span.path, record.id.qualified_name)].append(record)
    seeds = sorted(record.id.value for record in by_source[(symbol.path, symbol.qualname)])
    outgoing: dict[str, list[DependencyEdge]] = defaultdict(list)
    for edge in graph.edges:
        outgoing[edge.caller].append(edge)

    reachable: set[str] = set()
    queue = deque(seeds)
    edge_payload: list[dict[str, object]] = []
    while queue:
        current = queue.popleft()
        if current in reachable:
            continue
        reachable.add(current)
        for edge in sorted(
            outgoing[current],
            key=lambda item: (
                item.kind,
                item.target,
                item.provenance,
                item.confidence,
                item.dependency or "",
            ),
        ):
            edge_payload.append(
                {
                    "caller": edge.caller,
                    "dependency": edge.dependency,
                    "kind": edge.kind,
                    "target": edge.target,
                    "provenance": edge.provenance,
                    "confidence": edge.confidence,
                }
            )
            if edge.dependency in records:
                queue.append(edge.dependency)
    symbols = [
        {
            "id": record.id.value,
            "implementation_hash": record.implementation_hash,
            "signature_hash": record.signature_hash,
            "contract_hash": record.contract_hash,
            "declaration": record.declaration,
            "direct_effects": record.direct_effects,
            "unresolved": record.unresolved,
        }
        for record_id in sorted(reachable)
        if (record := records.get(record_id)) is not None
    ]
    return {
        "symbols": symbols,
        "edges": sorted(edge_payload, key=lambda item: json.dumps(item, sort_keys=True)),
    }


def verification_fingerprint(
    root: Path,
    graph: AnalysisGraph,
    symbol: SymbolContract,
    *,
    options: dict[str, object],
    tool_versions: dict[str, str] | None = None,
) -> str:
    contract = {
        "symbol": symbol.symbol,
        "path": symbol.path,
        "qualname": symbol.qualname,
        "kind": symbol.kind,
        "clauses": [(clause.kind, clause.expression, clause.raw) for clause in symbol.clauses],
        "effects": symbol.effects,
        "signature": repr(symbol.signature),
        "source_hash": symbol.source_hash,
    }
    return _digest(
        {
            "cache_schema": _CACHE_SCHEMA,
            "analyzer_schema": ANALYZER_SCHEMA,
            "repo_identity": _digest(str(root.resolve())),
            "registry_fingerprint": graph.registry_fingerprint,
            "dependency_graph": _dependency_payload(graph, symbol),
            "contract": contract,
            "options": options,
            "tool_versions": tool_versions or _tool_versions(),
            "python": sys.version,
            "platform": platform.platform(),
            "environment": _environment_fingerprint(),
        }
    )


class VerificationCache:
    def __init__(self, root: Path) -> None:
        self.path = root / ".ledger/contractledger/verification.sqlite3"
        self.last_error: str | None = None
        self.available = True
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            self.available = False
            self.last_error = str(exc)

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path, timeout=30)
        try:
            connection.execute("PRAGMA journal_mode=WAL")
            connection.execute(
                """CREATE TABLE IF NOT EXISTS verification_cache (
                    cache_key TEXT NOT NULL,
                    fingerprint TEXT NOT NULL,
                    status TEXT NOT NULL,
                    report TEXT NOT NULL,
                    created_at REAL NOT NULL,
                    PRIMARY KEY (cache_key, fingerprint)
                )"""
            )
        except sqlite3.Error:
            connection.close()
            raise
        return connection

    def load(self, cache_key: str, fingerprint: str) -> dict[str, Any] | None:
        if not self.available:
            return None
        try:
            with closing(self._connect()) as connection, connection:
                row = connection.execute(
                    "SELECT status, report FROM verification_cache "
                    "WHERE cache_key = ? AND fingerprint = ?",
                    (cache_key, fingerprint),
                ).fetchone()
        except sqlite3.DatabaseError as exc:
            self.last_error = str(exc)
            return None
        if row is None or row[0] != "passed":
            return None
        try:
            value = json.loads(row[1])
        except (TypeError, UnicodeDecodeError, json.JSONDecodeError):
            self.last_error = "cached verification report is malformed"
            return None
        report = _json_object(value)
        if (
            report is None
            or report.get("schema_version") != 2
            or report.get("status") != "passed"
            or report.get("ok") is not True
            or not isinstance(report.get("targets"), list)
            or not isinstance(report.get("conditions"), list)
            or not isinstance(report.get("coverage_gaps"), list)
            or not isinstance(report.get("duration_seconds"), (int, float))
        ):
            self.last_error = "cached verification report is not a valid passing result"
            return None
        return report

    def store(self, cache_key: str, fingerprint: str, report: dict[str, Any]) -> bool:
        if not self.available:
            return False
        if report.get("status") != "passed" or report.get("ok") is not True:
            return False
        serialized = json.dumps(report, sort_keys=True, separators=(",", ":"))
        try:
            with closing(self._connect()) as connection, connection:
                connection.execute("BEGIN IMMEDIATE")
                connection.execute(
                    "DELETE FROM verification_cache WHERE cache_key = ? AND fingerprint != ?",
                    (cache_key, fingerprint),
                )
                connection.execute(
                    "INSERT OR REPLACE INTO verification_cache "
                    "(cache_key, fingerprint, status, report, created_at) VALUES (?, ?, ?, ?, ?)",
                    (cache_key, fingerprint, "passed", serialized, time.time()),
                )
                connection.commit()
        except sqlite3.DatabaseError as exc:
            self.last_error = str(exc)
            return False
        return True


def verify_with_cache(
    root: Path,
    symbols: list[SymbolContract],
    graph: AnalysisGraph,
    *,
    target_label: str,
    backend_names: tuple[str, ...],
    selection: str,
    timeout: int,
    total_timeout: float,
    policy: str,
    min_valid_examples: int,
    strategy_modules: tuple[str, ...],
    skipped: list[dict[str, Any]],
    force_full: bool = False,
    backends: dict[str, Any] | None = None,
) -> tuple[dict[str, Any], int]:
    started = time.monotonic()
    options: dict[str, object] = {
        "backends": backend_names,
        "selection": selection,
        "timeout": timeout,
        "total_timeout": total_timeout,
        "policy": policy,
        "min_valid_examples": min_valid_examples,
        "strategy_modules": strategy_modules,
    }
    if force_full:
        report, status = verify_symbols(
            root,
            symbols,
            target_label=target_label,
            backend_names=backend_names,
            selection=selection,
            timeout=timeout,
            total_timeout=total_timeout,
            policy=policy,
            min_valid_examples=min_valid_examples,
            strategy_modules=strategy_modules,
            skipped=skipped,
            backends=backends,
        )
        report["cache"] = {"enabled": False, "reason": "conservative full verification"}
        return report, status

    cache = VerificationCache(root)
    deadline = time.monotonic() + total_timeout
    reports: list[dict[str, Any]] = []
    hits = 0
    misses = 0
    for symbol in symbols:
        cache_key = f"{symbol.symbol}\0{','.join(backend_names)}"
        fingerprint = verification_fingerprint(root, graph, symbol, options=options)
        cached = cache.load(cache_key, fingerprint)
        if cached is not None:
            for target in cached["targets"]:
                target["cache_hit"] = True
            reports.append(cached)
            hits += 1
            continue
        misses += 1
        remaining = max(deadline - time.monotonic(), 0.0)
        report, _ = verify_symbols(
            root,
            [symbol],
            target_label=target_label,
            backend_names=backend_names,
            selection=selection,
            timeout=timeout,
            total_timeout=remaining,
            policy=policy,
            min_valid_examples=min_valid_examples,
            strategy_modules=strategy_modules,
            skipped=[],
            backends=backends,
        )
        for target in report["targets"]:
            target["cache_hit"] = False
        if report.get("status") == "passed" and report.get("ok") is True:
            if not cache.store(cache_key, fingerprint, report):
                cache.last_error = cache.last_error or "passing result could not be stored"
        reports.append(report)

    conditions = [condition for report in reports for condition in report["conditions"]]
    targets = [target for report in reports for target in report["targets"]]
    status_name, status, by_status, valid_examples = summarize_conditions(
        conditions, policy, min_valid_examples
    )
    cache_state: dict[str, object] = {
        "enabled": True,
        "hits": hits,
        "misses": misses,
    }
    if cache.last_error:
        cache_state["warning"] = cache.last_error
    combined = {
        "schema_version": 2,
        "ok": status == 0,
        "status": status_name,
        "target": target_label,
        "backend_selection": selection,
        "backends": list(backend_names),
        "policy": policy,
        "budgets": {"per_condition_seconds": timeout, "total_seconds": total_timeout},
        "duration_seconds": round(time.monotonic() - started, 3),
        "summary": {
            "targets": len(targets),
            "conditions": len(conditions),
            "required_conditions": sum(condition["required"] for condition in conditions),
            "by_status": by_status,
            "valid_examples": valid_examples,
        },
        "conditions": conditions,
        "targets": targets,
        "skipped": skipped,
        "coverage_gaps": [gap for report in reports for gap in report["coverage_gaps"]],
        "cache": cache_state,
    }
    return combined, status
