from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
from pathlib import Path

from . import __version__
from .baseline import BASELINE_PATH, BaselineError, write_snapshot
from .baseline import accept as accept_baseline
from .baseline import diff as diff_baseline
from .baseline import load as load_baseline
from .checks import validate
from .config import Config, ConfigError, init_config, load_config
from .contracts import discover
from .model import Finding, ScanResult
from .runners import run_basedpyright, run_crosshair
from .view import DashboardData, render_dashboard


def _positive_int(value: str) -> int:
    parsed = int(value)
    if parsed <= 0:
        raise argparse.ArgumentTypeError("must be a positive integer")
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


def cmd_init(args: argparse.Namespace) -> int:
    path = init_config(_root())
    print(path.relative_to(_root()).as_posix())
    return 0


def cmd_scan(args: argparse.Namespace) -> int:
    _, _, result = _scan(args.path)
    symbols = result.symbols
    summary = {
        "symbols": len(symbols),
        "contracted": sum(symbol.has_contract for symbol in symbols),
    }
    data = {
        "schema_version": 1,
        "ok": result.ok,
        "symbols": [symbol.to_dict() for symbol in symbols],
        "findings": [finding.to_dict() for finding in result.findings],
        "summary": summary,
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
    symbols = target_result.symbols
    findings = list(dict.fromkeys((*target_result.findings, *full_result.findings)))
    findings.extend(validate(list(symbols), config))
    baseline = load_baseline(root)
    bdiff = diff_baseline(root, full_result.symbols) if full_result.ok else None
    if baseline is not None and bdiff is not None:
        findings.extend(
            Finding("error", "baseline-added", symbol, "unapproved contract added")
            for symbol in bdiff.added
        )
        findings.extend(
            Finding("error", "baseline-changed", symbol, "approved contract changed")
            for symbol in bdiff.changed
        )
        findings.extend(
            Finding("error", "baseline-removed", symbol, "approved contract removed")
            for symbol in bdiff.removed
        )
    errors = [finding for finding in findings if finding.level == "error"]
    data = {
        "schema_version": 1,
        "ok": not errors,
        "findings": [finding.to_dict() for finding in findings],
        "baseline": None if baseline is None or bdiff is None else bdiff.to_dict(),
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
    match = next((symbol for symbol in result.symbols if symbol.symbol == args.symbol), None)
    if match is None:
        if args.json:
            data = _error_data("unknown-symbol", f"Unknown symbol: {args.symbol}", args.symbol)
            data["symbol"] = None
            _json(data)
        else:
            print(f"Unknown symbol: {args.symbol}", file=sys.stderr)
        return 2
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
    full_result = target_result if _target(path) == root else discover(root, root, config)
    findings = list(dict.fromkeys((*target_result.findings, *full_result.findings)))
    findings.extend(validate(list(target_result.symbols), config))
    baseline = load_baseline(root)
    bdiff = diff_baseline(root, full_result.symbols) if full_result.ok else None
    contracted = [symbol for symbol in target_result.symbols if symbol.has_contract]
    public_symbols = [symbol for symbol in target_result.symbols if symbol.is_public]
    public_contracted = [symbol for symbol in public_symbols if symbol.has_contract]
    coverage = len(public_contracted) / len(public_symbols) if public_symbols else 1.0
    all_coverage = len(contracted) / len(target_result.symbols) if target_result.symbols else 1.0
    baseline_data = None if baseline is None or bdiff is None else bdiff.to_dict()
    data: dict[str, object] = {
        "schema_version": 1,
        "version": __version__,
        "ok": not any(finding.level == "error" for finding in findings),
        "target": path or ".",
        "symbols": len(target_result.symbols),
        "contracted": len(contracted),
        "public_symbols": len(public_symbols),
        "public_contracted": len(public_contracted),
        "contract_coverage": coverage,
        "public_contract_coverage": coverage,
        "all_symbol_contract_coverage": all_coverage,
        "validation_errors": sum(finding.level == "error" for finding in findings),
        "validation_warnings": sum(finding.level == "warning" for finding in findings),
        "findings": [finding.to_dict() for finding in findings],
        "baseline_present": baseline is not None,
        "baseline_scope": "repository",
        "baseline_mode": config.baseline_mode,
        "baseline": baseline_data,
    }
    dashboard = DashboardData(
        version=__version__,
        target=path or ".",
        symbols=len(target_result.symbols),
        contracted=len(contracted),
        public_symbols=len(public_symbols),
        public_contracted=len(public_contracted),
        validation_errors=sum(finding.level == "error" for finding in findings),
        validation_warnings=sum(finding.level == "warning" for finding in findings),
        findings=tuple(findings),
        baseline_present=baseline is not None,
        baseline_clean=None if bdiff is None else bdiff.clean,
        baseline_added=() if bdiff is None else tuple(bdiff.added),
        baseline_changed=() if bdiff is None else tuple(bdiff.changed),
        baseline_removed=() if bdiff is None else tuple(bdiff.removed),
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
        coverage = (
            dashboard.public_contracted / dashboard.public_symbols
            if dashboard.public_symbols
            else 1.0
        )
        print(
            f"Public contracts: {dashboard.public_contracted}/"
            f"{dashboard.public_symbols} ({coverage:.1%})"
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
    findings.extend(validate(list(result.symbols), config))
    errors = [finding for finding in findings if finding.level == "error"]
    if errors:
        for finding in errors:
            print(
                f"{finding.level.upper()} {finding.code}: {finding.message}",
                file=sys.stderr,
            )
        return 1
    print(accept_baseline(root, result.symbols).relative_to(root).as_posix())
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

    validation_findings = validate(list(scan_result.symbols), config)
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
    before_diff = diff_baseline(root, scan_result.symbols)
    before = {
        "present": before_baseline is not None,
        **before_diff.to_dict(),
        "clean": before_baseline is not None and before_diff.clean,
    }
    updated = before_baseline is None or not before_diff.clean
    if updated:
        write_snapshot(root, scan_result.symbols)

    after_baseline = load_baseline(root)
    after_diff = diff_baseline(root, scan_result.symbols)
    after = {
        "present": after_baseline is not None,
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
    if load_baseline(root) is None:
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
    result = diff_baseline(root, scan_result.symbols)
    data = {"schema_version": 1, "ok": result.clean, **result.to_dict()}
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


def cmd_verify(args: argparse.Namespace) -> int:
    config = load_config(_root())
    return run_crosshair(
        _target(args.path),
        args.timeout if args.timeout is not None else config.crosshair_timeout,
    )


def cmd_typecheck(args: argparse.Namespace) -> int:
    return run_basedpyright(_target(args.path))


def cmd_capabilities(args: argparse.Namespace) -> int:
    capabilities: dict[str, bool | str] = {
        "ast_discovery": True,
        "fail_closed_discovery": True,
        "pep316_contracts": True,
        "class_invariants": True,
        "effects_metadata": True,
        "effect_inference": False,
        "baseline_protection": True,
        "managed_baseline": True,
        "baseline_scope": "repository",
        "crosshair": "external_optional",
        "basedpyright": "external_optional",
        "json": True,
        "terminal_dashboard": True,
        "incremental_dependency_graph": False,
    }
    data = {"schema_version": 1, "ok": True, "capabilities": capabilities}
    if args.json:
        _json(data)
    else:
        for key, value in capabilities.items():
            print(f"{key}: {value}")
    return 0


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
        p.set_defaults(func=func)
    p = sub.add_parser("view", help="show a human-readable terminal dashboard")
    p.add_argument("path", nargs="?", default=".")
    p.add_argument("--width", type=int)
    p.add_argument("--no-color", action="store_true")
    p.set_defaults(func=cmd_view)
    p = sub.add_parser("inspect")
    p.add_argument("symbol")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_inspect)
    p = sub.add_parser("verify")
    p.add_argument("path", nargs="?", default=".")
    p.add_argument("--timeout", type=_positive_int)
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
