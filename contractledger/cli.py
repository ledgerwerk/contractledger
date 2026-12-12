from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .baseline import accept as accept_baseline
from .baseline import diff as diff_baseline
from .baseline import load as load_baseline
from .checks import validate
from .config import init_config, load_config
from .contracts import discover
from .model import Finding
from .runners import run_basedpyright, run_crosshair


def _root() -> Path:
    return Path.cwd().resolve()


def _target(value: str | None) -> Path:
    return (_root() / (value or ".")).resolve()


def _scan(path: str | None):
    root = _root()
    config = load_config(root)
    return root, config, discover(root, _target(path), config)


def _json(value) -> None:
    print(json.dumps(value, indent=2, sort_keys=True))


def cmd_init(args) -> int:
    path = init_config(_root())
    print(path.relative_to(_root()).as_posix())
    return 0


def cmd_scan(args) -> int:
    _, _, symbols = _scan(args.path)
    data = {
        "schema_version": 1,
        "symbols": [s.to_dict() for s in symbols],
        "summary": {
            "symbols": len(symbols),
            "contracted": sum(s.has_contract for s in symbols),
        },
    }
    if args.json:
        _json(data)
    else:
        print(
            f"{data['summary']['contracted']}/{data['summary']['symbols']} functions contracted"
        )
        for s in symbols:
            if s.has_contract:
                print(
                    f"{s.symbol} clauses={len(s.clauses)} effects={','.join(s.effects) or '-'}"
                )
    return 0


def cmd_check(args) -> int:
    root, config, symbols = _scan(args.path)
    findings = validate(symbols, config)
    baseline = load_baseline(root)
    bdiff = diff_baseline(root, symbols)
    if baseline is not None:
        findings.extend(
            Finding("error", "baseline-changed", s, "approved contract changed")
            for s in bdiff.changed
        )
        findings.extend(
            Finding("error", "baseline-removed", s, "approved contract removed")
            for s in bdiff.removed
        )
    errors = [f for f in findings if f.level == "error"]
    data = {
        "schema_version": 1,
        "ok": not errors,
        "findings": [f.to_dict() for f in findings],
        "baseline": None if baseline is None else bdiff.to_dict(),
    }
    if args.json:
        _json(data)
    else:
        for f in findings:
            print(f"{f.level.upper()} {f.code} {f.symbol or ''}: {f.message}")
        if baseline is None:
            print("INFO no approved baseline; run: contractledger baseline accept")
        print("OK" if not errors else f"FAILED ({len(errors)} error(s))")
    return 0 if not errors else 1


def cmd_inspect(args) -> int:
    _, _, symbols = _scan(None)
    match = next((s for s in symbols if s.symbol == args.symbol), None)
    if match is None:
        print(f"Unknown symbol: {args.symbol}", file=sys.stderr)
        return 2
    if args.json:
        _json(match.to_dict())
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


def cmd_status(args) -> int:
    root, config, symbols = _scan(args.path)
    findings = validate(symbols, config)
    baseline = load_baseline(root)
    bdiff = diff_baseline(root, symbols)
    contracted = [s for s in symbols if s.has_contract]
    coverage = len(contracted) / len(symbols) if symbols else 1.0
    data = {
        "schema_version": 1,
        "version": __version__,
        "symbols": len(symbols),
        "contracted": len(contracted),
        "contract_coverage": coverage,
        "validation_errors": sum(f.level == "error" for f in findings),
        "validation_warnings": sum(f.level == "warning" for f in findings),
        "baseline_present": baseline is not None,
        "baseline": None if baseline is None else bdiff.to_dict(),
    }
    if args.json:
        _json(data)
    else:
        print(f"ContractLedger {__version__}")
        print(f"Contracts: {len(contracted)}/{len(symbols)} ({coverage:.1%})")
        print(
            f"Validation: {data['validation_errors']} errors, {data['validation_warnings']} warnings"
        )
        print(
            "Baseline: absent"
            if baseline is None
            else f"Baseline: {'clean' if bdiff.clean else 'changed'}"
        )
    return 0


def cmd_baseline_accept(args) -> int:
    root, _, symbols = _scan(args.path)
    print(accept_baseline(root, symbols).relative_to(root).as_posix())
    return 0


def cmd_baseline_diff(args) -> int:
    root, _, symbols = _scan(args.path)
    if load_baseline(root) is None:
        print(
            "No approved baseline. Run: contractledger baseline accept", file=sys.stderr
        )
        return 2
    result = diff_baseline(root, symbols)
    if args.json:
        _json(result.to_dict())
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


def cmd_verify(args) -> int:
    config = load_config(_root())
    return run_crosshair(
        _target(args.path),
        args.timeout if args.timeout is not None else config.crosshair_timeout,
    )


def cmd_typecheck(args) -> int:
    return run_basedpyright(_target(args.path))


def cmd_capabilities(args) -> int:
    data = {
        "schema_version": 1,
        "capabilities": {
            "ast_discovery": True,
            "pep316_contracts": True,
            "effects_metadata": True,
            "effect_inference": False,
            "baseline_protection": True,
            "crosshair": "external_optional",
            "basedpyright": "external_optional",
            "json": True,
            "incremental_dependency_graph": False,
        },
    }
    _json(data) if args.json else [
        print(f"{k}: {v}") for k, v in data["capabilities"].items()
    ]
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
    p = sub.add_parser("inspect")
    p.add_argument("symbol")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_inspect)
    p = sub.add_parser("verify")
    p.add_argument("path", nargs="?", default=".")
    p.add_argument("--timeout", type=int)
    p.set_defaults(func=cmd_verify)
    p = sub.add_parser("typecheck")
    p.add_argument("path", nargs="?", default=".")
    p.set_defaults(func=cmd_typecheck)
    p = sub.add_parser("capabilities")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_capabilities)
    baseline = sub.add_parser("baseline")
    bsub = baseline.add_subparsers(dest="baseline_command", required=True)
    p = bsub.add_parser("accept")
    p.add_argument("path", nargs="?", default=".")
    p.set_defaults(func=cmd_baseline_accept)
    p = bsub.add_parser("diff")
    p.add_argument("path", nargs="?", default=".")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_baseline_diff)
    return parser


def main() -> None:
    args = build_parser().parse_args()
    raise SystemExit(args.func(args))
