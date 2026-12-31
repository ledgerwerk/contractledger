from __future__ import annotations

import argparse
import ast
import json
import math
import os
import shutil
import sys
import uuid
from pathlib import Path
from typing import Any, cast

from . import __version__
from .analysis import AnalysisGraph, SymbolRecord, analyze_project, detect_changes
from .baseline import BASELINE_PATH, BaselineError, write_snapshot
from .baseline import _load_supported as load_baseline  # pyright: ignore[reportPrivateUsage]
from .baseline import accept as accept_baseline
from .baseline import diff as diff_baseline
from .checks import validate
from .config import Config, ConfigError, init_config, load_config
from .contracts import discover
from .effect_analysis import EffectReport, Policy, analyze_effects
from .evidence import evidence_freshness
from .formatting import (
    FormatDiagnostic,
    FormatFilePlan,
    FormatSourceChangedError,
    plan_format_file,
    write_format_file,
)
from .impact import plan_impact
from .model import BaselineDiff, Finding, ScanResult, SymbolContract
from .runners import run_basedpyright, run_crosshair
from .runtime import latest_runtime_report
from .testing import run_observed_pytest, run_pytest
from .verification import verify_symbols
from .verification_cache import verify_with_cache
from .view import DashboardData, render_dashboard


def _as_json_object(value: object) -> dict[str, Any] | None:
    if not isinstance(value, dict):
        return None
    typed_value = cast(dict[object, object], value)
    if all(isinstance(key, str) for key in typed_value):
        return cast(dict[str, Any], typed_value)
    return None


def _positive_int(value: str) -> int:
    parsed = int(value)
    if parsed <= 0:
        raise argparse.ArgumentTypeError("must be a positive integer")
    return parsed


def _positive_float(value: str) -> float:
    try:
        parsed = float(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("must be a positive number") from exc
    if not math.isfinite(parsed) or parsed <= 0:
        raise argparse.ArgumentTypeError("must be a positive number")
    return parsed


def _root() -> Path:
    return Path.cwd().resolve()


def _target(value: str | None) -> Path:
    return (_root() / (value or ".")).resolve()


def _scan(path: str | None) -> tuple[Path, Config, ScanResult]:
    root = _root()
    config = load_config(root)
    return root, config, discover(root, _target(path), config)


def _json(value: object) -> None:
    print(json.dumps(value, indent=2, sort_keys=True))


def _error_data(code: str, message: str, symbol: str | None = None) -> dict[str, object]:
    finding = Finding("error", code, symbol, message)
    return {
        "schema_version": 1,
        "ok": False,
        "findings": [finding.to_dict()],
    }


def _baseline_summary(
    baseline: dict[str, object] | None,
    bdiff: BaselineDiff | None,
) -> dict[str, object] | None:
    if baseline is None or bdiff is None:
        return None
    return {
        **bdiff.to_dict(),
        "schema_version": baseline["schema_version"],
        "mode": baseline.get("mode"),
        "signature_protection_available": (
            baseline.get("schema_version") in (2, 3) and baseline.get("protect_signatures") is True
        ),
    }


def _has_invariant(symbol: SymbolContract) -> bool:
    return any(clause.kind == "inv" for clause in symbol.clauses)


def _postconditions_without_return(symbols: list[SymbolContract]) -> int:
    missing_return = 0
    for symbol in symbols:
        for clause in symbol.clauses:
            if clause.kind != "post" and not clause.kind.startswith("post["):
                continue
            try:
                tree = ast.parse(clause.expression, mode="eval")
            except SyntaxError:
                continue
            if not any(
                isinstance(node, ast.Name) and node.id == "__return__" for node in ast.walk(tree)
            ):
                missing_return += 1
    return missing_return


def cmd_init(args: argparse.Namespace) -> int:
    path = init_config(_root())
    print(path.relative_to(_root()).as_posix())
    return 0


def cmd_scan(args: argparse.Namespace) -> int:
    root, config, result = _scan(args.path)
    filters = {
        "public": getattr(args, "public", False),
        "behavior": getattr(args, "behavior", False),
        "effects": getattr(args, "effects", False),
    }
    public_definitions = {symbol.symbol for symbol in result.symbols}
    if filters["public"]:
        if config.public_mode == "exports":
            public_result = result if _target(args.path) == root else discover(root, root, config)
            public_definitions = {export.definition for export in public_result.exports}
        else:
            public_definitions = {symbol.symbol for symbol in result.symbols if symbol.is_public}
    symbols = [
        symbol
        for symbol in result.symbols
        if symbol.symbol in public_definitions
        and (not filters["behavior"] or symbol.has_behavior_contract)
        and (not filters["effects"] or symbol.has_effect_declaration)
    ]
    findings_by_code: dict[str, int] = {}
    for finding in result.findings:
        findings_by_code[finding.code] = findings_by_code.get(finding.code, 0) + 1
    summary = {
        "symbols": len(symbols),
        "contracted": sum(symbol.has_declaration for symbol in symbols),
        "declarations": sum(symbol.has_declaration for symbol in symbols),
        "behavior_contracts": sum(symbol.has_behavior_contract for symbol in symbols),
        "effect_declarations": sum(symbol.has_effect_declaration for symbol in symbols),
        "exports": len(result.exports),
        "finding_count": len(result.findings),
        "filters": filters,
    }
    data: dict[str, object] = {
        "schema_version": 1,
        "ok": result.ok,
        "summary": summary,
    }
    include_symbols = not getattr(args, "summary", False) or getattr(args, "symbols", False)
    if include_symbols:
        data["symbols"] = [symbol.to_dict() for symbol in symbols]
        data["findings"] = [finding.to_dict() for finding in result.findings]
    else:
        data["finding_counts"] = {
            "errors": sum(finding.level == "error" for finding in result.findings),
            "warnings": sum(finding.level == "warning" for finding in result.findings),
            "by_code": dict(sorted(findings_by_code.items())),
        }
    if args.json:
        _json(data)
    else:
        for finding in result.findings:
            print(f"{finding.level.upper()} {finding.code}: {finding.message}")
        print(f"{summary['contracted']}/{summary['symbols']} symbols contracted")
        if not result.ok:
            print(f"FAILED ({len(result.findings)} scan finding(s))")
    return 0 if result.ok else 1


def cmd_check(args: argparse.Namespace) -> int:
    root, config, target_result = _scan(args.path)
    full_result = target_result if _target(args.path) == root else discover(root, root, config)
    findings = list(dict.fromkeys((*target_result.findings, *full_result.findings)))
    validation_result = full_result if config.public_mode == "exports" else target_result
    findings.extend(
        validate(
            list(validation_result.symbols),
            config,
            validation_result.exports,
        )
    )
    baseline = load_baseline(root)
    bdiff = (
        diff_baseline(root, full_result.symbols, config, full_result.exports)
        if full_result.ok
        else None
    )
    if baseline is not None and bdiff is not None:
        categorized_changes = set(
            bdiff.api_retargeted
            + bdiff.signature_changed
            + bdiff.behavior_changed
            + bdiff.effects_changed
        )
        findings.extend(
            Finding("error", "baseline-added", symbol, "unapproved contract added")
            for symbol in bdiff.added
            if symbol not in bdiff.api_added
        )
        findings.extend(
            Finding("error", "baseline-api-added", symbol, "public API export added")
            for symbol in bdiff.api_added
        )
        findings.extend(
            Finding("error", "baseline-changed", symbol, "approved contract changed")
            for symbol in bdiff.changed
            if symbol not in categorized_changes
        )
        findings.extend(
            Finding("error", "baseline-api-retargeted", symbol, "public API export retargeted")
            for symbol in bdiff.api_retargeted
        )
        findings.extend(
            Finding("error", "baseline-signature-changed", symbol, "protected signature changed")
            for symbol in bdiff.signature_changed
        )
        findings.extend(
            Finding("error", "baseline-behavior-changed", symbol, "behavior contract changed")
            for symbol in bdiff.behavior_changed
        )
        findings.extend(
            Finding("error", "baseline-effects-changed", symbol, "effects declaration changed")
            for symbol in bdiff.effects_changed
        )
        findings.extend(
            Finding("error", "baseline-removed", symbol, "approved contract removed")
            for symbol in bdiff.removed
            if symbol not in bdiff.api_removed
        )
        findings.extend(
            Finding("error", "baseline-api-removed", symbol, "public API export removed")
            for symbol in bdiff.api_removed
        )
        if bdiff.mode_changed:
            findings.append(
                Finding(
                    "error",
                    "baseline-mode-changed",
                    None,
                    "public surface mode differs from the baseline",
                )
            )
        if bdiff.signature_protection_changed:
            findings.append(
                Finding(
                    "error",
                    "baseline-signature-protection-changed",
                    None,
                    "signature protection differs from or is unavailable in the baseline",
                )
            )
    errors = [finding for finding in findings if finding.level == "error"]
    data = {
        "schema_version": 1,
        "ok": not errors,
        "findings": [finding.to_dict() for finding in findings],
        "baseline": _baseline_summary(baseline, bdiff),
    }
    if args.json:
        _json(data)
    else:
        for finding in findings:
            print(
                f"{finding.level.upper()} {finding.code} {finding.symbol or ''}: {finding.message}"
            )
        if baseline is None:
            print(
                "INFO no baseline; run: contractledger baseline sync"
                if config.baseline_mode == "managed"
                else "INFO no approved baseline; run: contractledger baseline accept"
            )
        print("OK" if not errors else f"FAILED ({len(errors)} error(s))")
    return 0 if not errors else 1


def _effect_policy(config: Config, strict: bool = False) -> Policy:
    return "strict" if strict or config.effects_mode == "strict" else "audit"


def _effect_report(
    root: Path, config: Config, policy: Policy
) -> tuple[AnalysisGraph, EffectReport]:
    graph = analyze_project(root)
    report = analyze_effects(
        graph,
        policy=policy,
        require_declarations=config.effects_require_declarations,
        allowed_effects=config.effects_allow,
    )
    return graph, report


def cmd_effects_scan(args: argparse.Namespace) -> int:
    root = _root()
    config = load_config(root)
    _, report = _effect_report(root, config, "inventory")
    if args.json:
        _json(report.to_dict())
    else:
        print(report.render())
    return 0


def cmd_effects_check(args: argparse.Namespace) -> int:
    root = _root()
    config = load_config(root)
    _, report = _effect_report(root, config, _effect_policy(config, args.strict))
    if args.json:
        _json(report.to_dict())
    else:
        print(report.render())
    return 0 if report.ok else 1


def cmd_effects_graph(args: argparse.Namespace) -> int:
    root = _root()
    config = load_config(root)
    graph, report = _effect_report(root, config, "inventory")
    graph_data = graph.to_dict()
    graph_data["root"] = "."
    payload = {"schema_version": 1, "graph": graph_data, "effects": report.to_dict()}
    if args.json:
        _json(payload)
    else:
        print(f"Effect graph: {len(graph.symbols)} symbols, {len(graph.edges)} edges")
        print(report.render())
        for edge in graph.edges[:40]:
            print(f"  {edge.caller} --{edge.kind}/{edge.confidence}--> {edge.target}")
        if len(graph.edges) > 40:
            print(f"  ... {len(graph.edges) - 40} additional edges omitted")
    return 0


def _runtime_findings(
    graph: AnalysisGraph, runtime_report: dict[str, Any], policy: Policy
) -> tuple[list[dict[str, object]], bool]:
    records_by_path: dict[str, list[SymbolRecord]] = {}
    for record in graph.symbols:
        records_by_path.setdefault(record.span.path, []).append(record)
    findings: list[dict[str, Any]] = []
    attribution_complete = True
    events = runtime_report.get("events", [])
    if not isinstance(events, list):
        return findings, False
    for raw_event in cast(list[object], events):
        event = _as_json_object(raw_event)
        if event is None:
            attribution_complete = False
            continue
        source = _as_json_object(event.get("source"))
        if source is None:
            attribution_complete = False
            event["symbol"] = None
            continue
        path = source.get("path")
        line = source.get("line")
        if not isinstance(path, str) or not isinstance(line, int):
            attribution_complete = False
            event["symbol"] = None
            continue
        candidates = [
            record
            for record in records_by_path.get(path, [])
            if record.span.start_line <= line <= record.span.end_line
        ]
        if not candidates:
            attribution_complete = False
            event["symbol"] = None
            event["symbol_attribution"] = "unknown"
            continue
        symbol = min(
            candidates,
            key=lambda record: (
                record.span.end_line - record.span.start_line,
                record.id.value,
            ),
        )
        event["symbol"] = symbol.id.value
        event["declared"] = list(symbol.declaration)
        event["declaration_status"] = "declared" if symbol.declaration else "missing"
        effect = event.get("effect")
        allowed = set(symbol.declaration) - {"pure"}
        if symbol.declaration and isinstance(effect, str) and effect not in allowed:
            findings.append(
                {
                    "code": "CL-EFFECT-004",
                    "level": "error" if policy == "strict" else "warning",
                    "symbol": symbol.id.value,
                    "path": path,
                    "line": line,
                    "test_id": event.get("test_id"),
                    "effect": effect,
                    "declared": list(symbol.declaration),
                    "event_type": event.get("event_type"),
                    "message": f"observed effect {effect} is outside the declared upper bound",
                    "remediation": "Remove the operation or request explicit contract approval.",
                }
            )
    findings.sort(
        key=lambda item: (
            str(item["path"]),
            int(item["line"]),
            str(item["symbol"]),
            str(item["effect"]),
        )
    )
    return findings, attribution_complete


def cmd_effects_verify(args: argparse.Namespace) -> int:
    root = _root()
    config = load_config(root)
    policy = _effect_policy(config, args.strict)
    graph, static_report = _effect_report(root, config, policy)
    pytest_args = tuple(args.pytest_args)
    if pytest_args and pytest_args[0] == "--":
        pytest_args = pytest_args[1:]
    report_path = root / ".ledger/contractledger/runs" / f"runtime-{uuid.uuid4().hex}.json"
    pytest_status, stdout, stderr = run_observed_pytest(root, pytest_args, report_path)
    if args.json:
        if stdout:
            print(stdout, file=sys.stderr, end="")
        if stderr:
            print(stderr, file=sys.stderr, end="")
    else:
        if stdout:
            print(stdout, end="")
        if stderr:
            print(stderr, file=sys.stderr, end="")
    try:
        runtime_value = json.loads(report_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError):
        runtime_value = None
    runtime_report: dict[str, Any] | None = _as_json_object(runtime_value)
    if runtime_report is None or runtime_report.get("schema_version") != 1:
        runtime_report = {
            "schema_version": 1,
            "complete": False,
            "pytest_exit_status": pytest_status,
            "overflow": False,
            "unattributed_events": 0,
            "infrastructure_events": 0,
            "events": [],
            "error": "runtime report is missing or invalid",
        }
    runtime_findings, symbol_attribution_complete = _runtime_findings(graph, runtime_report, policy)
    runtime_report["symbol_attribution_complete"] = symbol_attribution_complete
    complete = runtime_report.get("complete") is True and symbol_attribution_complete
    if policy == "strict" and not complete:
        runtime_findings.append(
            {
                "code": "CL-EFFECT-005",
                "effect": "runtime-observation",
                "message": "Strict verification requires complete, attributable runtime evidence.",
            }
        )
    ok = (
        pytest_status == 0
        and static_report.ok
        and not runtime_findings
        and (policy != "strict" or complete)
    )
    payload: dict[str, object] = {
        "schema_version": 1,
        "ok": ok,
        "policy": policy,
        "pytest_exit_status": pytest_status,
        "static": static_report.to_dict(),
        "runtime": runtime_report,
        "runtime_findings": runtime_findings,
    }
    if args.json:
        _json(payload)
    else:
        print(
            "Runtime observation: "
            f"{len(cast(list[object], runtime_report.get('events', [])))} event group(s), "
            f"{'complete' if complete else 'incomplete'}"
        )
        print(static_report.render())
        for finding in runtime_findings:
            level = str(finding.get("level", "error")).upper()
            path = finding.get("path", "")
            line = finding.get("line", "")
            symbol = finding.get("symbol", "")
            print(f"{level} {finding['code']} {path}:{line} {symbol}: {finding['message']}")
    if pytest_status != 0:
        return pytest_status
    return 1 if policy == "strict" and not ok else 0


def cmd_inspect(args: argparse.Namespace) -> int:
    _, _, result = _scan(None)
    if not result.ok:
        data = {
            "schema_version": 1,
            "ok": False,
            "symbol": None,
            "findings": [finding.to_dict() for finding in result.findings],
        }
        if args.json:
            _json(data)
        else:
            for finding in result.findings:
                print(f"{finding.level.upper()} {finding.code}: {finding.message}")
        return 1
    export_matches = [export for export in result.exports if export.symbol == args.symbol]
    match = next((symbol for symbol in result.symbols if symbol.symbol == args.symbol), None)
    if match is None and export_matches:
        definition = export_matches[0].definition
        match = next((symbol for symbol in result.symbols if symbol.symbol == definition), None)
    wants_exports = getattr(args, "exports", False)
    wants_signature = getattr(args, "signature", False)
    if wants_exports and (match is not None or export_matches):
        definition = match.symbol if match is not None else export_matches[0].definition
        related_exports = [export for export in result.exports if export.definition == definition]
        data = {
            "schema_version": 1,
            "ok": True,
            "symbol": args.symbol,
            "definition": definition,
            "exports": [export.to_dict() for export in related_exports],
        }
        if args.json:
            _json(data)
        else:
            print(f"Exports for: {definition}")
            for export in related_exports:
                print(f"{export.symbol} -> {export.definition}")
        return 0
    if match is None:
        if args.json:
            data = _error_data("unknown-symbol", f"Unknown symbol: {args.symbol}", args.symbol)
            data["symbol"] = None
            _json(data)
        else:
            print(f"Unknown symbol: {args.symbol}", file=sys.stderr)
        return 2
    if wants_signature:
        signature = match.signature.to_dict() if match.signature is not None else None
        data = {
            "schema_version": 1,
            "ok": True,
            "symbol": match.symbol,
            "signature": signature,
        }
        if args.json:
            _json(data)
        else:
            print(f"Signature: {match.symbol}")
            print(json.dumps(signature, sort_keys=True))
        return 0
    data = {"schema_version": 1, "ok": True, "symbol": match.to_dict()}
    if args.json:
        _json(data)
    else:
        print(f"Symbol: {match.symbol}")
        print(f"Location: {match.path}:{match.lineno}-{match.end_lineno}")
        print(f"Source hash: {match.source_hash}")
        for clause in match.clauses:
            print(f"  {clause.raw}")
        if match.effects:
            print("Effects:")
            for effect in match.effects:
                print(f"  - {effect}")
    return 0


def _status_data(path: str | None) -> tuple[dict[str, object], DashboardData]:
    root, config, target_result = _scan(path)
    analysis_graph = analyze_project(root)
    effect_policy = _effect_policy(config)
    effect_report = analyze_effects(
        analysis_graph,
        policy=effect_policy,
        require_declarations=config.effects_require_declarations,
        allowed_effects=config.effects_allow,
    )
    evidence_status, evidence_reasons = evidence_freshness(root, analysis_graph)
    runtime_report = latest_runtime_report(root)
    observed_events: int | None = None
    if runtime_report is not None:
        events = runtime_report.get("events")
        if isinstance(events, list):
            observed_events = 0
            for raw_event in cast(list[object], events):
                event = _as_json_object(raw_event)
                if event is None:
                    continue
                count = event.get("count", 1)
                if isinstance(count, int):
                    observed_events += count
    full_result = target_result if _target(path) == root else discover(root, root, config)
    findings = list(dict.fromkeys((*target_result.findings, *full_result.findings)))
    validation_result = full_result if config.public_mode == "exports" else target_result
    findings.extend(
        validate(
            list(validation_result.symbols),
            config,
            validation_result.exports,
        )
    )
    baseline = load_baseline(root)
    bdiff = (
        diff_baseline(root, full_result.symbols, config, full_result.exports)
        if full_result.ok
        else None
    )
    contracted = [symbol for symbol in target_result.symbols if symbol.has_declaration]
    behavior = [symbol for symbol in target_result.symbols if symbol.has_behavior_contract]
    effects = [symbol for symbol in target_result.symbols if symbol.has_effect_declaration]
    if config.public_mode == "exports":
        public_exports = full_result.exports
        definitions_by_id = {symbol.symbol: symbol for symbol in full_result.symbols}
        public_definitions = [
            definitions_by_id[export.definition]
            for export in public_exports
            if export.definition in definitions_by_id
        ]
        public_symbol_count = len(public_exports)
        public_contracted = [
            export
            for export in public_exports
            if (definition := definitions_by_id.get(export.definition)) is not None
            and definition.has_declaration
        ]
        public_behavior = [
            export
            for export in public_exports
            if (definition := definitions_by_id.get(export.definition)) is not None
            and definition.has_behavior_contract
        ]
        public_effects = [
            export
            for export in public_exports
            if (definition := definitions_by_id.get(export.definition)) is not None
            and definition.has_effect_declaration
        ]
    else:
        public_symbols = [symbol for symbol in target_result.symbols if symbol.is_public]
        public_definitions = public_symbols
        public_symbol_count = len(public_symbols)
        public_contracted = [symbol for symbol in public_symbols if symbol.has_declaration]
        public_behavior = [symbol for symbol in public_symbols if symbol.has_behavior_contract]
        public_effects = [symbol for symbol in public_symbols if symbol.has_effect_declaration]
    public_classes = [symbol for symbol in public_definitions if symbol.kind == "class"]
    public_classes_with_invariants = [symbol for symbol in public_classes if _has_invariant(symbol)]
    public_api_functions = [
        symbol for symbol in public_definitions if symbol.kind in ("function", "async_function")
    ]
    public_effects_only = [
        symbol
        for symbol in public_definitions
        if symbol.has_effect_declaration and not symbol.has_behavior_contract
    ]
    classes = [symbol for symbol in target_result.symbols if symbol.kind == "class"]
    classes_with_invariants = [symbol for symbol in classes if _has_invariant(symbol)]
    effects_only = [
        symbol
        for symbol in target_result.symbols
        if symbol.has_effect_declaration and not symbol.has_behavior_contract
    ]
    public_class_invariant_coverage = (
        len(public_classes_with_invariants) / len(public_classes) if public_classes else 1.0
    )
    class_invariant_coverage = len(classes_with_invariants) / len(classes) if classes else 1.0
    public_effects_only_coverage = (
        len(public_effects_only) / public_symbol_count if public_symbol_count else 1.0
    )
    effects_only_coverage = (
        len(effects_only) / len(target_result.symbols) if target_result.symbols else 1.0
    )
    public_api_functions_without_behavior = sum(
        not symbol.has_behavior_contract for symbol in public_api_functions
    )
    public_postconditions_without_return = _postconditions_without_return(public_api_functions)
    quality_audit = {
        "effects_only_declarations": len(effects_only),
        "public_effects_only_declarations": len(public_effects_only),
        "classes_without_invariants": len(classes) - len(classes_with_invariants),
        "public_classes_without_invariants": (
            len(public_classes) - len(public_classes_with_invariants)
        ),
        "public_api_functions_without_behavior": public_api_functions_without_behavior,
        "public_postconditions_without_return": public_postconditions_without_return,
    }
    coverage = len(public_contracted) / public_symbol_count if public_symbol_count else 1.0
    public_behavior_coverage = (
        len(public_behavior) / public_symbol_count if public_symbol_count else 1.0
    )
    public_effect_coverage = (
        len(public_effects) / public_symbol_count if public_symbol_count else 1.0
    )
    all_coverage = len(contracted) / len(target_result.symbols) if target_result.symbols else 1.0
    all_behavior_coverage = (
        len(behavior) / len(target_result.symbols) if target_result.symbols else 1.0
    )
    all_effect_coverage = (
        len(effects) / len(target_result.symbols) if target_result.symbols else 1.0
    )
    baseline_data = _baseline_summary(baseline, bdiff)
    data: dict[str, object] = {
        "schema_version": 1,
        "version": __version__,
        "ok": not any(finding.level == "error" for finding in findings),
        "target": path or ".",
        "symbols": len(target_result.symbols),
        "contracted": len(contracted),
        "declarations": len(contracted),
        "behavior_contracts": len(behavior),
        "effect_declarations": len(effects),
        "public_symbols": public_symbol_count,
        "public_contracted": len(public_contracted),
        "public_declarations": len(public_contracted),
        "public_behavior_contracts": len(public_behavior),
        "public_effect_declarations": len(public_effects),
        "effects_only_declarations": len(effects_only),
        "public_effects_only_declarations": len(public_effects_only),
        "effects_only_coverage": effects_only_coverage,
        "public_effects_only_coverage": public_effects_only_coverage,
        "classes": len(classes),
        "classes_with_invariants": len(classes_with_invariants),
        "class_invariant_coverage": class_invariant_coverage,
        "public_classes": len(public_classes),
        "public_classes_with_invariants": len(public_classes_with_invariants),
        "public_class_invariant_coverage": public_class_invariant_coverage,
        "public_api_functions_without_behavior": public_api_functions_without_behavior,
        "public_postconditions_without_return": public_postconditions_without_return,
        "quality_audit": quality_audit,
        "contract_coverage": coverage,
        "public_contract_coverage": coverage,
        "public_declaration_coverage": coverage,
        "public_behavior_coverage": public_behavior_coverage,
        "public_effect_coverage": public_effect_coverage,
        "all_symbol_contract_coverage": all_coverage,
        "all_symbol_declaration_coverage": all_coverage,
        "all_symbol_behavior_coverage": all_behavior_coverage,
        "all_symbol_effect_coverage": all_effect_coverage,
        "validation_errors": sum(finding.level == "error" for finding in findings),
        "validation_warnings": sum(finding.level == "warning" for finding in findings),
        "findings": [finding.to_dict() for finding in findings],
        "effect_analysis": {
            "policy": effect_report.policy,
            "inferred_effects": sum(len(symbol.inferred) for symbol in effect_report.symbols),
            "unresolved_pairs": sum(len(symbol.unresolved) for symbol in effect_report.symbols),
            "findings": len(effect_report.findings),
            "observed_events": observed_events,
        },
        "incremental_evidence": {
            "status": evidence_status,
            "reasons": list(evidence_reasons),
        },
        "baseline_present": baseline is not None,
        "baseline_scope": "repository",
        "baseline_mode": config.baseline_mode,
        "public_surface_mode": config.public_mode,
        "baseline": baseline_data,
    }
    dashboard = DashboardData(
        version=__version__,
        target=path or ".",
        symbols=len(target_result.symbols),
        contracted=len(contracted),
        public_symbols=public_symbol_count,
        public_contracted=len(public_contracted),
        validation_errors=sum(finding.level == "error" for finding in findings),
        validation_warnings=sum(finding.level == "warning" for finding in findings),
        findings=tuple(findings),
        baseline_present=baseline is not None,
        baseline_clean=None if bdiff is None else bdiff.clean,
        public_behavior=len(public_behavior),
        public_effects=len(public_effects),
        behavior=len(behavior),
        effects=len(effects),
        baseline_added=() if bdiff is None else tuple(bdiff.added),
        baseline_changed=() if bdiff is None else tuple(bdiff.changed),
        baseline_removed=() if bdiff is None else tuple(bdiff.removed),
        classes=len(classes),
        classes_with_invariants=len(classes_with_invariants),
        public_classes=len(public_classes),
        public_classes_with_invariants=len(public_classes_with_invariants),
        public_effects_only=len(public_effects_only),
        public_api_functions_without_behavior=public_api_functions_without_behavior,
        public_postconditions_without_return=public_postconditions_without_return,
        inferred_effects=sum(len(symbol.inferred) for symbol in effect_report.symbols),
        effect_unknowns=sum(len(symbol.unresolved) for symbol in effect_report.symbols),
        effect_findings=len(effect_report.findings),
        observed_effects=observed_events,
        incremental_evidence=evidence_status,
    )
    return data, dashboard


def cmd_status(args: argparse.Namespace) -> int:
    data, dashboard = _status_data(args.path)
    if args.json:
        _json(data)
    else:
        print(f"ContractLedger {dashboard.version}")
        print(f"Target: {dashboard.target}")
        print(f"Baseline mode: {data['baseline_mode']}")
        for label, numerator, denominator in (
            ("Public declarations", dashboard.public_contracted, dashboard.public_symbols),
            ("Public effects", dashboard.public_effects, dashboard.public_symbols),
            ("Public behavior clauses", dashboard.public_behavior, dashboard.public_symbols),
            (
                "Public class invariants",
                dashboard.public_classes_with_invariants,
                dashboard.public_classes,
            ),
            ("All declarations", dashboard.contracted, dashboard.symbols),
            ("All effects", dashboard.effects, dashboard.symbols),
            ("All behavior clauses", dashboard.behavior, dashboard.symbols),
            ("All class invariants", dashboard.classes_with_invariants, dashboard.classes),
        ):
            coverage = numerator / denominator if denominator else 1.0
            print(f"{label}: {numerator}/{denominator} ({coverage:.1%})")
        print(f"Public effects-only declarations: {dashboard.public_effects_only}")
        print(
            "Public API functions without behavior: "
            f"{dashboard.public_api_functions_without_behavior}"
        )
        print(
            "Public postconditions without __return__: "
            f"{dashboard.public_postconditions_without_return}"
        )
        print(
            f"Validation: {dashboard.validation_errors} errors, "
            f"{dashboard.validation_warnings} warnings"
        )
        if not dashboard.baseline_present:
            print("Baseline: absent")
        else:
            print(f"Repository baseline: {'clean' if dashboard.baseline_clean else 'changed'}")
        for finding in dashboard.findings:
            print(f"{finding.level.upper()} {finding.code}: {finding.message}")
    return 0 if bool(data["ok"]) else 1


def cmd_view(args: argparse.Namespace) -> int:
    data, dashboard = _status_data(args.path)
    terminal_width = shutil.get_terminal_size((96, 24)).columns
    width = args.width if args.width is not None else terminal_width
    color = not args.no_color and "NO_COLOR" not in os.environ and sys.stdout.isatty()
    print(render_dashboard(dashboard, width=width, color=color))
    return 0 if bool(data["ok"]) else 1


def cmd_baseline_accept(args: argparse.Namespace) -> int:
    root, config, result = _scan(None)
    findings = list(result.findings)
    findings.extend(validate(list(result.symbols), config, result.exports))
    errors = [finding for finding in findings if finding.level == "error"]
    if errors:
        for finding in errors:
            print(
                f"{finding.level.upper()} {finding.code}: {finding.message}",
                file=sys.stderr,
            )
        return 1
    accepted_path = accept_baseline(root, result.symbols, config, result.exports)
    print(accepted_path.relative_to(root).as_posix())
    return 0


def cmd_baseline_sync(args: argparse.Namespace) -> int:
    root = _root()
    config = load_config(root)
    if config.baseline_mode != "managed":
        data = _error_data(
            "managed-baseline-disabled",
            'baseline sync requires [baseline].mode = "managed"',
        )
        if args.json:
            _json(data)
        else:
            print(
                "ERROR managed-baseline-disabled: sync requires managed mode",
                file=sys.stderr,
            )
        return 2

    scan_result = discover(root, root, config)
    findings = list(scan_result.findings)
    if not scan_result.ok:
        data = {
            "schema_version": 1,
            "ok": False,
            "findings": [finding.to_dict() for finding in findings],
        }
        if args.json:
            _json(data)
        else:
            for finding in findings:
                print(f"{finding.level.upper()} {finding.code}: {finding.message}", file=sys.stderr)
        return 1

    validation_findings = validate(list(scan_result.symbols), config, scan_result.exports)
    findings.extend(validation_findings)
    if any(finding.level == "error" for finding in validation_findings):
        data = {
            "schema_version": 1,
            "ok": False,
            "findings": [finding.to_dict() for finding in findings],
        }
        if args.json:
            _json(data)
        else:
            for finding in findings:
                print(f"{finding.level.upper()} {finding.code}: {finding.message}", file=sys.stderr)
        return 1

    before_baseline = load_baseline(root)
    before_diff = diff_baseline(root, scan_result.symbols, config, scan_result.exports)
    before = {
        "present": before_baseline is not None,
        "schema_version": None if before_baseline is None else before_baseline["schema_version"],
        "signature_protection_available": (
            before_baseline is not None
            and before_baseline.get("schema_version") in (2, 3)
            and before_baseline.get("protect_signatures") is True
        ),
        **before_diff.to_dict(),
        "clean": before_baseline is not None and before_diff.clean,
    }
    updated = (
        before_baseline is None or before_baseline["schema_version"] != 3 or not before_diff.clean
    )
    if updated:
        write_snapshot(root, scan_result.symbols, config, scan_result.exports)

    after_baseline = load_baseline(root)
    after_diff = diff_baseline(root, scan_result.symbols, config, scan_result.exports)
    after = {
        "present": after_baseline is not None,
        "schema_version": None if after_baseline is None else after_baseline["schema_version"],
        "signature_protection_available": (
            after_baseline is not None
            and after_baseline.get("schema_version") in (2, 3)
            and after_baseline.get("protect_signatures") is True
        ),
        **after_diff.to_dict(),
        "clean": after_baseline is not None and after_diff.clean,
    }
    if not after["clean"]:
        findings.append(
            Finding(
                "error",
                "baseline-sync-not-clean",
                None,
                "Baseline synchronization did not produce a clean diff",
            )
        )

    ok = bool(after["clean"]) and not any(finding.level == "error" for finding in findings)
    data = {
        "schema_version": 1,
        "ok": ok,
        "mode": "managed",
        "baseline_path": BASELINE_PATH.as_posix(),
        "updated": updated,
        "before": before,
        "after": after,
        "findings": [finding.to_dict() for finding in findings],
    }
    if args.json:
        _json(data)
    else:
        print(f"{'updated' if updated else 'already clean'} {BASELINE_PATH.as_posix()}")
        if not ok:
            for finding in findings:
                if finding.level == "error":
                    print(
                        f"{finding.level.upper()} {finding.code}: {finding.message}",
                        file=sys.stderr,
                    )
    return 0 if ok else 1


def cmd_baseline_diff(args: argparse.Namespace) -> int:
    root, config, scan_result = _scan(None)
    if not scan_result.ok:
        data = {
            "schema_version": 1,
            "ok": False,
            "findings": [finding.to_dict() for finding in scan_result.findings],
        }
        if args.json:
            _json(data)
        else:
            for finding in scan_result.findings:
                print(f"{finding.level.upper()} {finding.code}: {finding.message}")
        return 1
    baseline = load_baseline(root)
    if baseline is None:
        message = (
            "No baseline. Run: contractledger baseline sync"
            if config.baseline_mode == "managed"
            else "No approved baseline. Run: contractledger baseline accept"
        )
        if args.json:
            _json(_error_data("baseline-not-found", message))
        else:
            print(message, file=sys.stderr)
        return 2
    result = diff_baseline(root, scan_result.symbols, config, scan_result.exports)
    data = {
        "schema_version": 1,
        "ok": result.clean,
        **result.to_dict(),
        "baseline_schema_version": baseline["schema_version"],
        "baseline_mode": baseline.get("mode"),
        "signature_protection_available": (
            baseline.get("schema_version") in (2, 3) and baseline.get("protect_signatures") is True
        ),
    }
    if args.json:
        _json(data)
    else:
        print("clean" if result.clean else "changed")
        for label, values in (
            ("ADDED", result.added),
            ("CHANGED", result.changed),
            ("REMOVED", result.removed),
        ):
            for value in values:
                print(f"{label} {value}")
    return 0 if result.clean else 1


def _verification_preflight(
    symbols: tuple[SymbolContract, ...],
) -> tuple[list[SymbolContract], dict[str, Any]]:
    eligible: list[SymbolContract] = []
    skipped: list[dict[str, Any]] = []
    clause_less: list[dict[str, Any]] = []
    for symbol in symbols:
        record: dict[str, Any] = {
            "symbol": symbol.symbol,
            "path": symbol.path,
            "lineno": symbol.lineno,
            "kind": symbol.kind,
            "effects": list(symbol.effects),
        }
        if not symbol.has_behavior_contract:
            clause_less.append(record)
        elif symbol.effects == ("pure",):
            eligible.append(symbol)
        else:
            record["reason"] = "effects-not-declared" if not symbol.effects else "non-pure-effects"
            skipped.append(record)
    plan: dict[str, Any] = {
        "eligible": [
            {
                "symbol": symbol.symbol,
                "path": symbol.path,
                "lineno": symbol.lineno,
                "kind": symbol.kind,
                "effects": list(symbol.effects),
            }
            for symbol in eligible
        ],
        "skipped": skipped,
        "clause_less": clause_less,
        "counts": {
            "eligible": len(eligible),
            "skipped": len(skipped),
            "clause_less": len(clause_less),
        },
    }
    return eligible, plan


def _reject_multiline_legacy_crosshair(
    symbols: tuple[SymbolContract, ...] | list[SymbolContract],
) -> bool:
    unsupported = [
        symbol for symbol in symbols if any("\n" in clause.raw for clause in symbol.clauses)
    ]
    if not unsupported:
        return False
    for symbol in unsupported:
        print(
            "UNSUPPORTED multiline_contract_unsupported: CrossHair's PEP 316 parser does not "
            f"support parenthesized multiline clauses for {symbol.symbol}; use "
            "--backend hypothesis or structured --backend auto/all for explicit fallback results.",
            file=sys.stderr,
        )
    return True


def _cmd_verify_report(args: argparse.Namespace) -> int:
    root, config, result = _scan(args.path)
    selection = getattr(args, "backend", None) or "crosshair"
    backend_names = {
        "crosshair": ("crosshair",),
        "hypothesis": ("hypothesis",),
        "auto": ("crosshair", "hypothesis"),
        "all": ("crosshair", "hypothesis"),
    }[selection]
    policy = getattr(args, "policy", None) or "strict-symbolic"
    if not result.ok:
        report = {
            "schema_version": 2,
            "ok": False,
            "status": "invalid_source_or_contract",
            "target": args.path,
            "backends": list(backend_names),
            "policy": policy,
            "findings": [finding.to_dict() for finding in result.findings],
            "conditions": [],
            "targets": [],
            "coverage_gaps": [],
        }
        if getattr(args, "json", False):
            _json(report)
        else:
            for finding in result.findings:
                print(f"{finding.level.upper()} {finding.code}: {finding.message}", file=sys.stderr)
        return 2

    pure_eligible, preflight = _verification_preflight(result.symbols)
    pure_only = getattr(args, "pure_only", False)
    selected_symbols = (
        pure_eligible
        if pure_only
        else [symbol for symbol in result.symbols if symbol.has_behavior_contract]
    )
    changed_requested = getattr(args, "changed", False)
    incremental_graph = analyze_project(root) if changed_requested else None
    change_set = (
        detect_changes(root, getattr(args, "base", "HEAD"), current_graph=incremental_graph)
        if incremental_graph is not None
        else None
    )
    force_full = bool(change_set and change_set.full_run_required)
    incremental_fallback_reasons = list(change_set.fallback_reasons) if change_set else []
    impacted_ids: set[str] = set(change_set.impacted_symbols) if change_set else set()
    if incremental_graph is not None and not force_full:
        unresolved_impact = any(
            edge.caller in impacted_ids
            and edge.dependency is None
            and edge.kind in {"call", "unresolved"}
            for edge in incremental_graph.edges
        )
        if unresolved_impact:
            force_full = True
            incremental_fallback_reasons.append("Impacted symbols have unresolved dependencies")
    if force_full and not incremental_fallback_reasons:
        incremental_fallback_reasons.append(
            "Change mapping requires conservative full verification"
        )
    if change_set is not None and incremental_graph is not None and not force_full:
        impacted_ids = set(change_set.impacted_symbols)
        impacted_contracts = {
            (record.span.path, record.id.qualified_name)
            for record in incremental_graph.symbols
            if record.id.value in impacted_ids
        }
        affected = [
            symbol
            for symbol in selected_symbols
            if (symbol.path, symbol.qualname) in impacted_contracts
        ]
        if affected:
            selected_symbols = affected
    skipped = list(preflight["skipped"])
    skipped.extend(preflight["clause_less"])
    timeout = args.timeout if args.timeout is not None else config.crosshair_timeout
    min_valid_examples = getattr(args, "min_valid_examples", 100)
    total_timeout = getattr(args, "total_timeout", None)
    if total_timeout is None:
        condition_count = sum(len(symbol.clauses) for symbol in selected_symbols)
        total_timeout = max(float(timeout) * max(condition_count, 1) + 5.0, 5.0)
    if changed_requested and incremental_graph is not None:
        report, status = verify_with_cache(
            root,
            selected_symbols,
            incremental_graph,
            target_label=args.path,
            backend_names=backend_names,
            selection=selection,
            timeout=timeout,
            total_timeout=total_timeout,
            policy=policy,
            min_valid_examples=min_valid_examples,
            strategy_modules=tuple(getattr(args, "strategy_modules", [])),
            skipped=skipped,
            force_full=force_full,
        )
        report["incremental"] = {
            "requested": True,
            "base": getattr(args, "base", "HEAD"),
            "changes": change_set.to_dict() if change_set is not None else None,
            "full_run_required": force_full,
            "fallback_reasons": incremental_fallback_reasons,
            "selected_contracts": [symbol.symbol for symbol in selected_symbols],
        }
    else:
        report, status = verify_symbols(
            root,
            selected_symbols,
            target_label=args.path,
            backend_names=backend_names,
            selection=selection,
            timeout=timeout,
            total_timeout=total_timeout,
            policy=policy,
            min_valid_examples=min_valid_examples,
            strategy_modules=tuple(getattr(args, "strategy_modules", [])),
            skipped=skipped,
        )
    report["findings"] = []
    report["pure_only"] = pure_only
    if getattr(args, "json", False):
        _json(report)
    else:
        print(f"Verification {report['status']}: {report['summary']['conditions']} conditions")
        for condition in report["conditions"]:
            print(
                f"{condition['target']} {condition['id']} "
                f"{condition['source']['path']}:{condition['source']['line']}: "
                f"{condition['status']}"
            )
        for target in report["targets"]:
            for attempt in target["attempts"]:
                diagnostics = "\\n".join(
                    part for part in (attempt.get("stdout", ""), attempt.get("stderr", "")) if part
                )
                if diagnostics:
                    print(diagnostics, file=sys.stderr)
    return status


def cmd_verify(args: argparse.Namespace) -> int:
    plan_requested = getattr(args, "plan", False)
    pure_only = getattr(args, "pure_only", False)
    structured = bool(
        getattr(args, "json", False)
        or getattr(args, "backend", None)
        or getattr(args, "policy", None)
        or getattr(args, "total_timeout", None)
        or getattr(args, "strategy_modules", [])
        or getattr(args, "changed", False)
        or getattr(args, "min_valid_examples", 100) != 100
    )
    if not plan_requested and structured:
        return _cmd_verify_report(args)
    if not plan_requested and not pure_only:
        _, config, scan_result = _scan(args.path)
        if _reject_multiline_legacy_crosshair(scan_result.symbols):
            return 2
        return run_crosshair(
            _target(args.path),
            args.timeout if args.timeout is not None else config.crosshair_timeout,
        )

    root, config, result = _scan(args.path)
    eligible, plan = _verification_preflight(result.symbols)
    if plan_requested:
        if not getattr(args, "json", False):
            print("verify --plan requires --json", file=sys.stderr)
            return 2
        _json(
            {
                "schema_version": 1,
                "ok": result.ok,
                "target": args.path or ".",
                **plan,
                "findings": [finding.to_dict() for finding in result.findings],
            }
        )
        return 0 if result.ok else 1
    if not result.ok:
        for finding in result.findings:
            print(f"{finding.level.upper()} {finding.code}: {finding.message}", file=sys.stderr)
        return 1
    if not eligible:
        print("No explicitly pure behavioral declarations are eligible for verification.")
        return 0
    timeout = args.timeout if args.timeout is not None else config.crosshair_timeout
    targets = [f"{root / symbol.path}:{symbol.lineno}" for symbol in eligible]
    if _reject_multiline_legacy_crosshair(eligible):
        return 2
    return run_crosshair(_target(args.path), timeout, targets=targets)


def _format_error(
    code: str,
    message: str,
    path: str,
    line_length: int = 0,
) -> dict[str, object]:
    return FormatDiagnostic("error", code, message, path, line_length, False).to_dict()


def _format_target_has_symlink(root: Path, target: Path) -> bool:
    lexical_target = Path(os.path.abspath(target))
    try:
        relative = lexical_target.relative_to(root)
    except ValueError:
        return False
    current = root
    for part in relative.parts:
        current = current / part
        if current.is_symlink():
            return True
    return False


def _collect_format_plans(
    root: Path,
    paths: list[str],
    config: Config,
    *,
    line_length_override: int | None,
    ruff_config_override: Path | None,
) -> tuple[list[FormatFilePlan], list[dict[str, object]], bool]:
    groups: dict[Path, dict[str, SymbolContract]] = {}
    diagnostics: list[dict[str, object]] = []
    fatal = False
    seen_targets: set[Path] = set()

    for value in paths:
        raw_target = Path(value)
        raw_target = raw_target if raw_target.is_absolute() else root / raw_target
        try:
            target_label = Path(os.path.abspath(raw_target)).relative_to(root).as_posix()
        except ValueError:
            target_label = raw_target.as_posix()
        if _format_target_has_symlink(root, raw_target):
            diagnostics.append(
                _format_error(
                    "format-symlink-unsupported",
                    "Refusing to follow a symbolic-link formatting target.",
                    target_label,
                )
            )
            fatal = True
            continue
        try:
            target = raw_target.resolve()
        except OSError as exc:
            diagnostics.append(_format_error("format-io-error", str(exc), target_label))
            fatal = True
            continue
        if target in seen_targets:
            continue
        seen_targets.add(target)
        result = discover(root, target, config)
        if result.findings:
            for finding in result.findings:
                diagnostics.append(
                    FormatDiagnostic(
                        "error",
                        finding.code,
                        finding.message,
                        target_label,
                        0,
                        False,
                        finding.symbol,
                        source_span=(
                            finding.source_span.to_dict()
                            if finding.source_span is not None
                            else None
                        ),
                    ).to_dict()
                )
            fatal = True
        for symbol in result.symbols:
            source_path = root / symbol.path
            groups.setdefault(source_path, {})[symbol.symbol] = symbol

    plans: list[FormatFilePlan] = []
    for source_path, symbols_by_name in sorted(groups.items(), key=lambda item: item[0].as_posix()):
        try:
            plans.append(
                plan_format_file(
                    root,
                    source_path,
                    tuple(symbols_by_name.values()),
                    config,
                    line_length_override=line_length_override,
                    ruff_config_override=ruff_config_override,
                )
            )
        except (OSError, UnicodeError, ValueError) as exc:
            diagnostics.append(
                _format_error(
                    "format-io-error",
                    str(exc),
                    source_path.relative_to(root).as_posix(),
                )
            )
            fatal = True
    return plans, diagnostics, fatal


def _format_findings(
    plans: list[FormatFilePlan], initial: list[dict[str, object]]
) -> list[dict[str, object]]:
    return initial + [diagnostic.to_dict() for plan in plans for diagnostic in plan.diagnostics]


def _format_exit_status(
    mode: str,
    plans: list[FormatFilePlan],
    findings: list[dict[str, object]],
    fatal: bool,
) -> int:
    if fatal or any(
        finding.get("code")
        in {
            "format-policy-unresolved",
            "format-symlink-unsupported",
            "unsafe-format-rewrite",
            "format-write-failed",
        }
        and finding.get("level") == "error"
        for finding in findings
    ):
        return 2
    if any(finding.get("code") == "contract-unformattable" for finding in findings):
        return 1
    if mode in ("check", "diff") and any(plan.changed for plan in plans):
        return 1
    return 0


def cmd_format(args: argparse.Namespace) -> int:
    root = _root().resolve()
    config = load_config(root)
    mode = "write" if args.write else "diff" if args.diff else "check"
    paths = args.paths or ["."]
    ruff_config_override = Path(args.ruff_config) if args.ruff_config else None
    plans, initial_diagnostics, fatal = _collect_format_plans(
        root,
        paths,
        config,
        line_length_override=args.line_length,
        ruff_config_override=ruff_config_override,
    )
    written_count = 0

    if mode == "write" and not fatal and not any(plan.blocking for plan in plans):
        changed_plans = [plan for plan in plans if plan.changed]
        for plan in changed_plans:
            try:
                if plan.path.is_symlink() or plan.path.read_bytes() != plan.original_bytes:
                    raise FormatSourceChangedError(
                        f"Source changed during formatting: {plan.relative_path}"
                    )
            except OSError as exc:
                initial_diagnostics.append(
                    _format_error("format-write-failed", str(exc), plan.relative_path)
                )
                fatal = True
                break
        if not fatal:
            for plan in changed_plans:
                try:
                    write_format_file(plan)
                    written_count += 1
                except (OSError, ValueError) as exc:
                    initial_diagnostics.append(
                        _format_error("format-write-failed", str(exc), plan.relative_path)
                    )
                    fatal = True
                    break
        if written_count and not fatal:
            final_paths = [plan.relative_path for plan in plans]
            plans, final_diagnostics, final_fatal = _collect_format_plans(
                root,
                final_paths,
                config,
                line_length_override=args.line_length,
                ruff_config_override=ruff_config_override,
            )
            initial_diagnostics = final_diagnostics
            fatal = final_fatal or any(plan.changed for plan in plans)
            if fatal and not final_fatal:
                initial_diagnostics.append(
                    _format_error(
                        "unsafe-format-rewrite",
                        "A second formatting pass still found changes.",
                        ", ".join(plan.relative_path for plan in plans if plan.changed),
                    )
                )

    findings = _format_findings(plans, initial_diagnostics)
    status = _format_exit_status(mode, plans, findings, fatal)
    file_data: list[dict[str, object]] = []
    for plan in plans:
        data = plan.to_dict()
        if mode == "diff":
            data["diff"] = plan.unified_diff()
        file_data.append(data)
    data = {
        "schema_version": 1,
        "mode": mode,
        "ok": status == 0,
        "files": file_data,
        "findings": findings,
        "summary": {
            "files": len(plans),
            "changed_files": sum(plan.changed for plan in plans),
            "written_files": written_count,
            "finding_count": len(findings),
        },
    }
    if args.json:
        _json(data)
    else:
        for finding in findings:
            print(
                f"{str(finding['level']).upper()} {finding['code']} "
                f"{finding['path']}: {finding['message']}"
            )
        if mode == "diff":
            for plan in plans:
                if plan.changed:
                    print(plan.unified_diff(), end="")
        if mode == "write":
            print(f"Formatted {written_count} file(s)" if written_count else "No changes needed")
        elif status == 1:
            print(f"Formatting findings: {len(findings)}")
        elif status == 0:
            print("Contract formatting is clean")
    return status


def cmd_typecheck(args: argparse.Namespace) -> int:
    return run_basedpyright(_target(args.path))


def cmd_capabilities(args: argparse.Namespace) -> int:
    capabilities: dict[str, bool | str] = {
        "ast_discovery": True,
        "fail_closed_discovery": True,
        "pep316_contracts": True,
        "contract_formatting": True,
        "class_invariants": True,
        "effects_metadata": True,
        "effect_inference": "best_effort_ast",
        "runtime_effect_observation": True,
        "baseline_protection": True,
        "managed_baseline": True,
        "baseline_scope": "repository",
        "crosshair": "external_optional",
        "hypothesis": "external_optional",
        "basedpyright": "external_optional",
        "json": True,
        "terminal_dashboard": True,
        "impact_planner": True,
        "incremental_dependency_graph": True,
        "incremental_pytest_backend": "optional_pytest_testmon",
        "incremental_contract_verification": True,
    }
    data = {"schema_version": 1, "ok": True, "capabilities": capabilities}
    if args.json:
        _json(data)
    else:
        for key, value in capabilities.items():
            print(f"{key}: {value}")
    return 0


def cmd_impact(args: argparse.Namespace) -> int:
    plan = plan_impact(_root(), args.base)
    if args.json:
        _json(plan.to_dict())
        return 0
    print(f"Base commit: {plan.base_commit or '<unavailable>'}")
    print(f"Evidence quality: {plan.evidence_quality}")
    if plan.full_run_required:
        print("Full suite required.")
        for reason in plan.fallback_reasons:
            print(f"  - {reason}")
    else:
        print("Planned tests:")
        for nodeid, reasons in plan.test_reasons:
            print(f"  {nodeid}: {', '.join(reasons)}")
    return 0


def cmd_test(args: argparse.Namespace) -> int:
    pytest_args = tuple(args.pytest_args)
    if pytest_args and pytest_args[0] == "--":
        pytest_args = pytest_args[1:]
    status, execution = run_pytest(_root(), args.mode, pytest_args, base=args.base)
    if execution.error:
        print(f"ERROR {execution.error}", file=sys.stderr)
    if execution.fallback_reason:
        print(f"FALLBACK {execution.fallback_reason}", file=sys.stderr)
    if execution.evidence_status:
        print(f"EVIDENCE {execution.evidence_status}", file=sys.stderr)
    return status


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="contractledger")
    parser.add_argument("--version", action="version", version=__version__)
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("init")
    p.set_defaults(func=cmd_init)
    for name, func in (
        ("scan", cmd_scan),
        ("check", cmd_check),
        ("status", cmd_status),
    ):
        p = sub.add_parser(name)
        p.add_argument("path", nargs="?", default=".")
        p.add_argument("--json", action="store_true")
        if name == "scan":
            p.add_argument("--summary", action="store_true", help="omit detailed symbol records")
            p.add_argument("--symbols", action="store_true", help="include detailed symbol records")
            p.add_argument("--public", action="store_true", help="select public symbols")
            p.add_argument(
                "--behavior", action="store_true", help="select symbols with behavior clauses"
            )
            p.add_argument(
                "--effects", action="store_true", help="select symbols with effects metadata"
            )
        p.set_defaults(func=func)
    p = sub.add_parser("impact", help="explain conservative test impact for a Git base")
    p.add_argument("--base", default="HEAD", help="Git base ref (default: HEAD)")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_impact)
    effects = sub.add_parser("effects", help="inventory, check, graph, or observe effects")
    effect_sub = effects.add_subparsers(dest="effects_command", required=True)
    for name, func in (
        ("scan", cmd_effects_scan),
        ("check", cmd_effects_check),
        ("graph", cmd_effects_graph),
    ):
        effect_command = effect_sub.add_parser(name)
        effect_command.add_argument("--json", action="store_true")
        if name == "check":
            effect_command.add_argument("--strict", action="store_true")
        effect_command.set_defaults(func=func)
    effect_command = effect_sub.add_parser("verify")
    effect_command.add_argument("--strict", action="store_true")
    effect_command.add_argument("--json", action="store_true")
    effect_command.add_argument(
        "pytest_args", nargs=argparse.REMAINDER, help="arguments forwarded to pytest after --"
    )
    effect_command.set_defaults(func=cmd_effects_verify)
    p = sub.add_parser("test", help="run pytest with full, learning, or testmon-selected execution")
    test_mode = p.add_mutually_exclusive_group(required=True)
    test_mode.add_argument("--all", action="store_const", const="all", dest="mode")
    test_mode.add_argument("--learn", action="store_const", const="learn", dest="mode")
    test_mode.add_argument("--changed", action="store_const", const="changed", dest="mode")
    p.add_argument("--base", default="HEAD", help="Git base ref for --changed (default: HEAD)")
    p.add_argument(
        "pytest_args",
        nargs=argparse.REMAINDER,
        help="arguments forwarded to pytest after --",
    )
    p.set_defaults(func=cmd_test)
    p = sub.add_parser("format", help="check, diff, or safely write contract formatting")
    p.add_argument("paths", nargs="*", help="Python files or directories to format")
    format_mode = p.add_mutually_exclusive_group()
    format_mode.add_argument("--check", action="store_true", help="report formatting findings only")
    format_mode.add_argument("--diff", action="store_true", help="show proposed formatting changes")
    format_mode.add_argument(
        "--write", action="store_true", help="atomically write safe formatting changes"
    )
    p.add_argument("--line-length", type=_positive_int, help="explicit contract line-length limit")
    p.add_argument("--ruff-config", help="explicit Ruff configuration path")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_format)
    p = sub.add_parser("view", help="show a human-readable terminal dashboard")
    p.add_argument("path", nargs="?", default=".")
    p.add_argument("--width", type=int)
    p.add_argument("--no-color", action="store_true")
    p.set_defaults(func=cmd_view)
    p = sub.add_parser("inspect")
    p.add_argument("symbol")
    p.add_argument("--json", action="store_true")
    inspect_mode = p.add_mutually_exclusive_group()
    inspect_mode.add_argument(
        "--exports", action="store_true", help="inspect public export identities"
    )
    inspect_mode.add_argument(
        "--signature", action="store_true", help="inspect canonical signature data"
    )
    p.set_defaults(func=cmd_inspect)
    p = sub.add_parser("verify")
    p.add_argument("path", nargs="?", default=".")
    p.add_argument(
        "--changed", action="store_true", help="reuse passing evidence for unaffected symbols"
    )
    p.add_argument("--base", default="HEAD", help="Git base ref for --changed (default: HEAD)")
    p.add_argument(
        "--timeout",
        type=_positive_int,
        help="CrossHair's per-condition timeout in seconds",
    )
    p.add_argument(
        "--pure-only", action="store_true", help="verify explicitly pure declarations only"
    )
    p.add_argument("--plan", action="store_true", help="show a non-executing verifier preflight")
    p.add_argument(
        "--json",
        action="store_true",
        help="emit JSON, including structured verification unless --plan is selected",
    )
    p.add_argument(
        "--backend",
        choices=("crosshair", "hypothesis", "auto", "all"),
        help="verification backend (default: crosshair)",
    )
    p.add_argument(
        "--policy",
        choices=("strict-symbolic", "tested"),
        help="assurance policy for structured verification (default: strict-symbolic)",
    )
    p.add_argument(
        "--total-timeout",
        type=_positive_float,
        help="whole-run wall-clock timeout in seconds",
    )
    p.add_argument(
        "--min-valid-examples",
        type=_positive_int,
        default=100,
        help="minimum valid Hypothesis examples per required condition (default: 100)",
    )
    p.add_argument(
        "--strategy-module",
        dest="strategy_modules",
        action="append",
        default=[],
        help="import a custom Hypothesis strategy module (repeatable)",
    )
    p.set_defaults(func=cmd_verify)
    p = sub.add_parser("typecheck")
    p.add_argument("path", nargs="?", default=".")
    p.set_defaults(func=cmd_typecheck)
    p = sub.add_parser("capabilities")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_capabilities)
    baseline = sub.add_parser("baseline")
    bsub = baseline.add_subparsers(dest="baseline_command", required=True)
    p = bsub.add_parser("sync")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_baseline_sync)
    p = bsub.add_parser("accept")
    p.set_defaults(func=cmd_baseline_accept)
    p = bsub.add_parser("diff")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_baseline_diff)
    return parser


def main() -> None:
    args = build_parser().parse_args()
    try:
        status = args.func(args)
    except ConfigError as exc:
        if getattr(args, "json", False):
            _json(_error_data(exc.code, str(exc)))
        else:
            print(f"ERROR {exc.code}: {exc}", file=sys.stderr)
        status = 2
    except BaselineError as exc:
        if getattr(args, "json", False):
            _json(_error_data(exc.code, str(exc)))
        else:
            print(f"ERROR {exc.code}: {exc}", file=sys.stderr)
        status = 1
    except OSError as exc:
        message = str(exc)
        if getattr(args, "json", False):
            _json(_error_data("operation-failed", message))
        else:
            print(f"ERROR operation-failed: {message}", file=sys.stderr)
        status = 2
    raise SystemExit(status)
