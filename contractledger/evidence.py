from __future__ import annotations

import hashlib
import json
import os
import platform
import sqlite3
import sys
from contextlib import closing
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from typing import Any, cast

from .analysis import ANALYZER_SCHEMA, AnalysisGraph

EVIDENCE_SCHEMA = 1
EVIDENCE_PATH = Path(".ledger/contractledger/evidence.sqlite3")


def _json_object(value: object) -> dict[str, Any] | None:
    if not isinstance(value, dict):
        return None
    typed_value = cast(dict[object, object], value)
    if all(isinstance(key, str) for key in typed_value):
        return cast(dict[str, Any], typed_value)
    return None


def _string_list(value: object) -> list[str]:
    if isinstance(value, list):
        items = cast(list[object], value)
        return [item for item in items if isinstance(item, str)]
    return []


def _environment() -> dict[str, str]:
    versions = {
        "python": platform.python_version(),
        "platform": sys.platform,
        "implementation": platform.python_implementation(),
        "machine": platform.machine(),
    }
    for package in ("pytest", "pytest-cov", "coverage", "pytest-testmon"):
        try:
            versions[package] = version(package)
        except PackageNotFoundError:
            versions[package] = "unavailable"
    for key in (
        "PYTHONHASHSEED",
        "PYTHONOPTIMIZE",
        "PYTHONPATH",
        "PYTEST_ADDOPTS",
        "PYTEST_DISABLE_PLUGIN_AUTOLOAD",
    ):
        if key in os.environ:
            versions[f"env:{key}"] = hashlib.sha256(os.environ[key].encode()).hexdigest()
    return versions


def _fingerprint(value: object) -> str:
    canonical = json.dumps(value, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode()).hexdigest()


def _repo_identity(root: Path) -> str:
    return _fingerprint(str(root.resolve()))


def _graph_fingerprint(graph: AnalysisGraph) -> str:
    symbols = [
        (
            item.id.value,
            item.implementation_hash,
            item.signature_hash,
            item.contract_hash,
            item.direct_effects,
            item.unresolved,
        )
        for item in graph.symbols
    ]
    edges = [
        (item.caller, item.dependency, item.kind, item.target, item.effect) for item in graph.edges
    ]
    return _fingerprint((ANALYZER_SCHEMA, graph.registry_fingerprint, symbols, edges))


def _coverage_contexts(
    root: Path, graph: AnalysisGraph, coverage_path: Path | None
) -> tuple[dict[str, dict[str, Any]], bool]:
    if coverage_path is None or not coverage_path.is_file():
        return {}, False
    try:
        from coverage import CoverageData
        from coverage.exceptions import CoverageException
    except ImportError:
        return {}, False
    data = CoverageData(basename=str(coverage_path))
    try:
        data.read()
    except (OSError, CoverageException):
        return {}, False

    symbols_by_path: dict[str, list[Any]] = {}
    for symbol in graph.symbols:
        symbols_by_path.setdefault(symbol.span.path, []).append(symbol)
    tests: dict[str, dict[str, Any]] = {}
    for filename in sorted(data.measured_files()):
        try:
            coverage_file = Path(filename)
            if not coverage_file.is_absolute():
                coverage_file = root / coverage_file
            relative = coverage_file.resolve().relative_to(root).as_posix()
        except ValueError:
            continue
        for line, contexts in data.contexts_by_lineno(filename).items():
            symbols = [
                symbol.id.value
                for symbol in symbols_by_path.get(relative, ())
                if symbol.span.start_line <= line <= symbol.span.end_line
            ]
            for context in contexts:
                nodeid, separator, phase = context.rpartition("|")
                if not separator or phase not in {"setup", "run", "teardown"} or not nodeid:
                    continue
                record = tests.setdefault(
                    nodeid,
                    {"symbols": set(), "paths": set(), "coverage_phases": set()},
                )
                record["symbols"].update(symbols)
                record["paths"].add(relative)
                record["coverage_phases"].add(phase)

    for record in tests.values():
        record["symbols"] = sorted(record["symbols"])
        record["paths"] = sorted(record["paths"])
        record["coverage_phases"] = sorted(record["coverage_phases"])
    return tests, True


def _source_hashes(root: Path, paths: list[str]) -> dict[str, str]:
    result: dict[str, str] = {}
    for relative in paths:
        try:
            content = (root / relative).read_bytes()
        except OSError:
            continue
        result[relative] = hashlib.sha256(content).hexdigest()
    return result


def _outcome(phases: dict[str, str]) -> str:
    if "failed" in phases.values():
        return "failed"
    if "passed" in phases.values():
        return "passed"
    if "skipped" in phases.values():
        return "skipped"
    return "unknown"


def _read_manifest(path: Path) -> dict[str, Any] | None:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError):
        return None
    manifest = _json_object(value)
    if manifest is None or manifest.get("schema_version") != 1:
        return None
    return manifest


def record_test_run(
    root: Path,
    graph: AnalysisGraph,
    manifest_path: Path,
    coverage_path: Path | None,
    *,
    run_id: str,
    mode: str,
    full_selection: bool,
) -> tuple[bool, str]:
    manifest = _read_manifest(manifest_path)
    if manifest is None:
        return False, "pytest evidence manifest is missing or invalid"
    context_tests, coverage_available = _coverage_contexts(root, graph, coverage_path)
    phases_by_test = _json_object(manifest.get("phases", {}))
    if phases_by_test is None:
        return False, "pytest evidence manifest has invalid phase data"

    tests: dict[str, dict[str, Any]] = {}
    for nodeid, raw_phases_value in sorted(phases_by_test.items()):
        raw_phases = _json_object(raw_phases_value)
        if raw_phases is None:
            continue
        phases = {key: str(value) for key, value in raw_phases.items()}
        coverage = context_tests.get(nodeid, {})
        paths = _string_list(coverage.get("paths", []))
        tests[nodeid] = {
            "symbols": _string_list(coverage.get("symbols", [])),
            "source_hashes": _source_hashes(root, paths),
            "phases": phases,
            "coverage_phases": _string_list(coverage.get("coverage_phases", [])),
            "outcome": _outcome(phases),
            "coverage_complete": bool(coverage.get("coverage_phases")),
            "run_id": run_id,
        }

    collected_value = manifest.get("collected", [])
    collected_items = (
        cast(list[object], collected_value) if isinstance(collected_value, list) else None
    )
    collected = (
        [item for item in collected_items if isinstance(item, str)]
        if collected_items is not None
        else []
    )
    all_collected_recorded = (
        collected_items is not None
        and len(collected) == len(collected_items)
        and set(collected) <= set(tests)
    )
    complete = bool(
        full_selection
        and manifest.get("complete") is True
        and coverage_available
        and all_collected_recorded
        and all(tests[nodeid]["coverage_complete"] for nodeid in collected)
    )
    environment = _environment()
    environment_fingerprint = _fingerprint(environment)
    registry_fingerprint = graph.registry_fingerprint
    repo_identity = _repo_identity(root)
    run = {
        "run_id": run_id,
        "mode": mode,
        "complete": complete,
        "exit_status": manifest.get("exit_status"),
        "collected": sorted(collected),
        "deselected": sorted(_string_list(manifest.get("deselected", []))),
        "coverage_available": coverage_available,
        "graph_fingerprint": _graph_fingerprint(graph),
    }

    path = root / EVIDENCE_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        with closing(sqlite3.connect(path, timeout=30)) as connection, connection:
            connection.execute(
                "CREATE TABLE IF NOT EXISTS evidence "
                "(singleton INTEGER PRIMARY KEY CHECK (singleton = 1), payload TEXT NOT NULL)"
            )
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute("SELECT payload FROM evidence WHERE singleton = 1").fetchone()
            payload: dict[str, Any]
            if row is None:
                payload = {}
            else:
                try:
                    stored = json.loads(row[0])
                    payload = _json_object(stored) or {}
                except json.JSONDecodeError:
                    payload = {}
            if (
                payload.get("schema_version") != EVIDENCE_SCHEMA
                or payload.get("analyzer_schema") != ANALYZER_SCHEMA
                or payload.get("registry_fingerprint") != registry_fingerprint
                or payload.get("repo_identity") != repo_identity
                or payload.get("environment_fingerprint") != environment_fingerprint
            ):
                payload = {"tests": {}, "runs": [], "learning_complete": False}
            stored_tests = _json_object(payload.get("tests"))
            if stored_tests is None:
                stored_tests = {}
                payload["tests"] = stored_tests
            stored_tests.update(tests)
            runs_value = payload.get("runs")
            if isinstance(runs_value, list):
                runs = cast(list[Any], runs_value)
            else:
                runs = []
                payload["runs"] = runs
            runs.append(run)
            payload.update(
                {
                    "schema_version": EVIDENCE_SCHEMA,
                    "analyzer_schema": ANALYZER_SCHEMA,
                    "registry_fingerprint": registry_fingerprint,
                    "environment": environment,
                    "repo_identity": repo_identity,
                    "environment_fingerprint": environment_fingerprint,
                    "graph_fingerprint": run["graph_fingerprint"],
                    "latest_run_id": run_id,
                    "latest_run_complete": complete,
                    "learning_complete": bool(payload.get("learning_complete")) or complete,
                    "tests": stored_tests,
                    "runs": runs[-20:],
                }
            )
            connection.execute(
                "INSERT INTO evidence(singleton, payload) VALUES(1, ?) "
                "ON CONFLICT(singleton) DO UPDATE SET payload=excluded.payload",
                (json.dumps(payload, sort_keys=True, separators=(",", ":")),),
            )
            connection.commit()
    except sqlite3.DatabaseError as exc:
        return False, f"could not update evidence database: {exc}"
    return True, "complete" if complete else "incomplete"


def load_evidence(root: Path) -> dict[str, Any] | None:
    path = root / EVIDENCE_PATH
    if not path.is_file():
        return None
    try:
        with closing(sqlite3.connect(path, timeout=5)) as connection, connection:
            row = connection.execute("SELECT payload FROM evidence WHERE singleton = 1").fetchone()
    except sqlite3.DatabaseError:
        return None
    if row is None:
        return None
    try:
        value = json.loads(row[0])
    except json.JSONDecodeError:
        return None
    evidence = _json_object(value)
    return (
        evidence
        if evidence is not None and evidence.get("schema_version") == EVIDENCE_SCHEMA
        else None
    )


def evidence_invalidation_reasons(
    evidence: dict[str, Any], graph: AnalysisGraph, root: Path
) -> tuple[str, ...]:
    reasons: list[str] = []
    if evidence.get("schema_version") != EVIDENCE_SCHEMA:
        reasons.append("evidence schema changed")
    if evidence.get("analyzer_schema") != ANALYZER_SCHEMA:
        reasons.append("analyzer schema changed")
    if evidence.get("registry_fingerprint") != graph.registry_fingerprint:
        reasons.append("effect registry changed")
    if evidence.get("repo_identity") != _repo_identity(root):
        reasons.append("repository identity changed")
    if evidence.get("environment_fingerprint") != _fingerprint(_environment()):
        reasons.append("Python, pytest, or coverage environment changed")
    return tuple(reasons)


def evidence_freshness(root: Path, graph: AnalysisGraph) -> tuple[str, tuple[str, ...]]:
    evidence = load_evidence(root)
    if evidence is None:
        return "missing", ("test evidence is missing or unreadable",)
    reasons = list(evidence_invalidation_reasons(evidence, graph, root))
    if evidence.get("graph_fingerprint") != _graph_fingerprint(graph):
        reasons.append("source dependency graph changed")
    if reasons:
        return "stale", tuple(reasons)
    if evidence.get("learning_complete") is not True:
        return "incomplete", ("no successful full learning run is recorded",)
    return "fresh", ()
