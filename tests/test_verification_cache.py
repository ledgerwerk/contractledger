from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from contractledger.analysis import analyze_sources
from contractledger.model import Clause, SymbolContract
from contractledger.verification_cache import (
    VerificationCache,
    verification_fingerprint,
    verify_with_cache,
)


def symbol_contract() -> SymbolContract:
    return SymbolContract(
        symbol="app.py:caller",
        path="app.py",
        qualname="caller",
        lineno=4,
        end_lineno=6,
        kind="function",
        is_public=True,
        parameters=(),
        annotated_parameters=(),
        return_annotated=True,
        clauses=(Clause("post[]", "__return__ >= 0", "post[]: __return__ >= 0"),),
    )


def passing_report(symbol: SymbolContract) -> dict[str, object]:
    condition = {
        "required": True,
        "status": "confirmed",
        "attempts": [{"backend": "crosshair", "status": "confirmed"}],
    }
    return {
        "schema_version": 2,
        "ok": True,
        "status": "passed",
        "target": ".",
        "backend_selection": "crosshair",
        "backends": ["crosshair"],
        "policy": "strict-symbolic",
        "budgets": {"per_condition_seconds": 1, "total_seconds": 5.0},
        "duration_seconds": 0.01,
        "summary": {"targets": 1, "conditions": 1, "required_conditions": 1},
        "conditions": [condition],
        "targets": [{"symbol": symbol.symbol, "attempts": []}],
        "coverage_gaps": [],
    }


class VerificationCacheTests(unittest.TestCase):
    def test_callee_implementation_change_invalidates_caller_fingerprint(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            before = analyze_sources(
                {"app.py": ("def callee():\n    return 1\n\ndef caller():\n    return callee()\n")},
                root=root,
            )
            after = analyze_sources(
                {"app.py": ("def callee():\n    return 2\n\ndef caller():\n    return callee()\n")},
                root=root,
            )
            symbol = symbol_contract()
            options = {"policy": "strict-symbolic", "timeout": 1}
            first = verification_fingerprint(
                root, before, symbol, options=options, tool_versions={"crosshair-tool": "1"}
            )
            changed_callee = verification_fingerprint(
                root, after, symbol, options=options, tool_versions={"crosshair-tool": "1"}
            )
            changed_tool = verification_fingerprint(
                root, before, symbol, options=options, tool_versions={"crosshair-tool": "2"}
            )

        self.assertNotEqual(first, changed_callee)
        self.assertNotEqual(first, changed_tool)

    def test_only_passing_results_are_reused(self):
        with tempfile.TemporaryDirectory() as temporary:
            cache = VerificationCache(Path(temporary))
            self.assertFalse(cache.store("symbol", "timeout", {"status": "timeout", "ok": False}))
            self.assertFalse(
                cache.store("symbol", "unsupported", {"status": "unsupported", "ok": False})
            )
            self.assertIsNone(cache.load("symbol", "timeout"))
            report = passing_report(symbol_contract())
            self.assertTrue(cache.store("symbol", "pass", report))
            self.assertEqual(cache.load("symbol", "pass"), report)
            self.assertIsNone(cache.load("symbol", "changed"))

    def test_force_full_keeps_the_existing_broader_verifier_path(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            graph = analyze_sources({"app.py": "def caller() -> int:\n    return 1\n"}, root=root)
            symbol = symbol_contract()
            result = passing_report(symbol)
            with patch(
                "contractledger.verification_cache.verify_symbols", return_value=(result, 0)
            ) as verify:
                report, status = verify_with_cache(
                    root,
                    [symbol],
                    graph,
                    target_label=".",
                    backend_names=("crosshair",),
                    selection="crosshair",
                    timeout=1,
                    total_timeout=5.0,
                    policy="strict-symbolic",
                    min_valid_examples=100,
                    strategy_modules=(),
                    skipped=[],
                    force_full=True,
                )
        self.assertEqual(status, 0)
        self.assertFalse(report["cache"]["enabled"])
        verify.assert_called_once()

    def test_incremental_wrapper_reuses_passing_symbol_evidence(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            graph = analyze_sources({"app.py": "def caller() -> int:\n    return 1\n"}, root=root)
            symbol = symbol_contract()
            result = passing_report(symbol)
            with patch(
                "contractledger.verification_cache.verify_symbols", return_value=(result, 0)
            ) as verify:
                first, first_status = verify_with_cache(
                    root,
                    [symbol],
                    graph,
                    target_label=".",
                    backend_names=("crosshair",),
                    selection="crosshair",
                    timeout=1,
                    total_timeout=5.0,
                    policy="strict-symbolic",
                    min_valid_examples=100,
                    strategy_modules=(),
                    skipped=[],
                )
                second, second_status = verify_with_cache(
                    root,
                    [symbol],
                    graph,
                    target_label=".",
                    backend_names=("crosshair",),
                    selection="crosshair",
                    timeout=1,
                    total_timeout=5.0,
                    policy="strict-symbolic",
                    min_valid_examples=100,
                    strategy_modules=(),
                    skipped=[],
                )

        self.assertEqual(first_status, 0)
        self.assertEqual(second_status, 0)
        self.assertEqual(first["cache"]["misses"], 1)
        self.assertEqual(second["cache"]["hits"], 1)
        self.assertTrue(second["targets"][0]["cache_hit"])
        verify.assert_called_once()
