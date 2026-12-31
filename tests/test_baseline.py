import hashlib
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from contractledger.baseline import (
    BASELINE_PATH,
    BaselineError,
    accept,
    current_contracts,
    current_snapshot,
    diff,
    load,
)
from contractledger.config import Config
from contractledger.contracts import discover

CONFIG = Config(
    include=(),
    exclude=(".git", ".ledger", ".venv", "__pycache__", "build", "dist", "tests"),
    require_public=False,
    crosshair_timeout=10,
)


def scan(root: Path):
    return discover(root, root, CONFIG).symbols


class BaselineTests(unittest.TestCase):
    def test_accept_is_deterministic_and_uses_atomic_replace(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "module.py").write_text(
                'def first() -> None:\n    """Effects:\n        pure"""\n',
                encoding="utf-8",
            )
            symbols = scan(root)
            real_replace = os.replace

            with patch("contractledger.baseline.os.replace", wraps=real_replace) as replace:
                path = accept(root, symbols)
                replace.assert_called_once()
                self.assertEqual(replace.call_args.args[0].parent, path.parent)
                self.assertEqual(replace.call_args.args[1], path)
            first_bytes = path.read_bytes()
            self.assertEqual(json.loads(first_bytes)["schema_version"], 3)

            accept(root, symbols)

            self.assertEqual(path.read_bytes(), first_bytes)

    def test_failed_atomic_replace_preserves_existing_baseline(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "module.py").write_text(
                'def first() -> None:\n    """Effects:\n        pure"""\n',
                encoding="utf-8",
            )
            path = accept(root, scan(root))
            original = path.read_bytes()
            symbols = scan(root)

            with (
                patch("contractledger.baseline.os.replace", side_effect=OSError("blocked")),
                self.assertRaises(OSError),
            ):
                accept(root, symbols)

            self.assertEqual(path.read_bytes(), original)
            self.assertEqual(list(path.parent.glob(".baseline.json.*.tmp")), [])

    def test_load_returns_none_only_when_baseline_is_missing(self):
        with tempfile.TemporaryDirectory() as td:
            self.assertIsNone(load(Path(td)))

    def test_load_rejects_schema3_baselines(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "module.py").write_text(
                'def f() -> bool:\n    """post[]: __return__ is True"""\n    return True\n',
                encoding="utf-8",
            )
            accept(root, scan(root))
            with self.assertRaises(BaselineError):
                load(root)

    def test_load_rejects_malformed_and_invalid_baselines(self):
        contract = {"symbol": "module.py:first", "clauses": [], "effects": ["pure"]}
        valid_fingerprint = hashlib.sha256(
            json.dumps(contract, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
        ).hexdigest()
        cases = [
            ("not-json", "invalid-baseline"),
            ([], "invalid-baseline"),
            ({"schema_version": 4, "contracts": {}}, "unsupported-baseline-schema"),
            ({"schema_version": 1, "contracts": []}, "invalid-baseline"),
            (
                {
                    "schema_version": 1,
                    "contracts": {"module.py:first": {"contract": []}},
                },
                "invalid-baseline",
            ),
            (
                {
                    "schema_version": 1,
                    "contracts": {"module.py:first": {"contract": contract}},
                },
                "baseline-fingerprint-invalid",
            ),
            (
                {
                    "schema_version": 1,
                    "contracts": {
                        "module.py:other": {
                            "fingerprint": valid_fingerprint,
                            "contract": contract,
                        }
                    },
                },
                "invalid-baseline",
            ),
            (
                {
                    "schema_version": 1,
                    "contracts": {
                        "module.py:first": {
                            "fingerprint": "A" * 64,
                            "contract": contract,
                        }
                    },
                },
                "baseline-fingerprint-invalid",
            ),
            (
                {
                    "schema_version": 1,
                    "contracts": {
                        "module.py:first": {
                            "fingerprint": "0" * 64,
                            "contract": contract,
                        }
                    },
                },
                "baseline-fingerprint-invalid",
            ),
        ]
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            path = root / BASELINE_PATH
            path.parent.mkdir(parents=True)
            for payload, expected_code in cases:
                with self.subTest(payload=payload):
                    if payload == "not-json":
                        path.write_text("{", encoding="utf-8")
                    else:
                        path.write_text(json.dumps(payload), encoding="utf-8")
                    with self.assertRaises(BaselineError) as raised:
                        load(root)
                    self.assertEqual(raised.exception.code, expected_code)

    def test_schema2_requires_all_categories_and_valid_fingerprints(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            path = root / BASELINE_PATH
            path.parent.mkdir(parents=True)
            symbols = {
                "module.py:first": {
                    "definition": "module.py:first",
                    "behavior": {"fingerprint": hashlib.sha256(b"[]").hexdigest(), "payload": []},
                    "effects": {"fingerprint": hashlib.sha256(b"[]").hexdigest(), "payload": []},
                }
            }
            path.write_text(
                json.dumps(
                    {
                        "schema_version": 2,
                        "mode": "names",
                        "protect_signatures": False,
                        "symbols": symbols,
                    }
                ),
                encoding="utf-8",
            )
            with self.assertRaises(BaselineError) as raised:
                load(root)
            self.assertEqual(raised.exception.code, "invalid-baseline")

            symbols["module.py:first"]["signature"] = None
            symbols["module.py:first"]["behavior"] = {
                "fingerprint": "0" * 64,
                "payload": [],
            }
            path.write_text(
                json.dumps(
                    {
                        "schema_version": 2,
                        "mode": "names",
                        "protect_signatures": False,
                        "symbols": symbols,
                    }
                ),
                encoding="utf-8",
            )
            with self.assertRaises(BaselineError) as raised:
                load(root)
            self.assertEqual(raised.exception.code, "baseline-fingerprint-invalid")

    def test_diff_reports_added_changed_and_removed_contracts(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            source = root / "module.py"
            source.write_text(
                '''
def first() -> None:
    """Effects:
        pure"""

def removed() -> None:
    """Effects:
        pure"""
''',
                encoding="utf-8",
            )
            accept(root, scan(root))
            source.write_text(
                '''
def first() -> None:
    """Effects:
        filesystem-read"""

def added() -> None:
    """Effects:
        pure"""
''',
                encoding="utf-8",
            )

            result = diff(root, scan(root))

            self.assertEqual(result.added, ["module.py:added"])
            self.assertEqual(result.changed, ["module.py:first"])
            self.assertEqual(result.removed, ["module.py:removed"])

    def test_schema3_identity_ignores_whitespace_and_outer_parentheses(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            source = root / "module.py"
            source.write_text(
                'def first(value: int) -> int:\n    """pre: value > 0"""\n    return value\n',
                encoding="utf-8",
            )
            baseline_path = accept(root, scan(root), CONFIG)
            self.assertEqual(json.loads(baseline_path.read_text())["schema_version"], 3)

            source.write_text(
                "def first(value: int) -> int:\n"
                '    """\n    pre: (\n        (value) > 0\n    )\n    """\n'
                "    return value\n",
                encoding="utf-8",
            )
            self.assertTrue(diff(root, scan(root), CONFIG).clean)

            source.write_text(
                'def first(value: int) -> int:\n    """pre: value >= 0"""\n    return value\n',
                encoding="utf-8",
            )
            changed = diff(root, scan(root), CONFIG)
            self.assertEqual(changed.behavior_changed, ["module.py:first"])

    def test_schema3_accepts_historical_dump_renderings_and_detects_real_drift(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            source = root / "module.py"
            source.write_text(
                'def first(x: object) -> bool:\n    """pre: f(x)"""\n    return True\n',
                encoding="utf-8",
            )
            baseline_path = accept(root, scan(root), CONFIG)
            stored = json.loads(baseline_path.read_text())
            classic = (
                "Expression(body=Call(func=Name(id='f', ctx=Load()), "
                "args=[Name(id='x', ctx=Load())], keywords=[]))"
            )
            behavior = stored["symbols"]["module.py:first"]["behavior"]
            behavior["payload"] = [{"kind": "pre", "expression": classic}]
            behavior["fingerprint"] = hashlib.sha256(
                json.dumps(
                    behavior["payload"],
                    sort_keys=True,
                    separators=(",", ":"),
                    ensure_ascii=False,
                ).encode()
            ).hexdigest()
            baseline_path.write_text(json.dumps(stored), encoding="utf-8")

            self.assertTrue(diff(root, scan(root), CONFIG).clean)

            source.write_text(
                'def first(x: object) -> bool:\n    """pre: f(y)"""\n    return True\n',
                encoding="utf-8",
            )
            changed = diff(root, scan(root), CONFIG)
            self.assertEqual(changed.behavior_changed, ["module.py:first"])

    def test_schema2_keeps_legacy_raw_expression_fingerprint_semantics(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            source = root / "module.py"
            source.write_text(
                'def first(value: int) -> int:\n    """pre: value > 0"""\n    return value\n',
                encoding="utf-8",
            )
            symbols = scan(root)
            baseline_path = root / BASELINE_PATH
            baseline_path.parent.mkdir(parents=True)
            baseline_path.write_text(
                json.dumps(current_snapshot(symbols, (), CONFIG)),
                encoding="utf-8",
            )
            original = baseline_path.read_bytes()

            self.assertEqual(load(root)["schema_version"], 2)
            self.assertTrue(diff(root, symbols, CONFIG).clean)
            source.write_text(
                "def first(value: int) -> int:\n"
                '    """\n    pre: (\n        value > 0\n    )\n    """\n'
                "    return value\n",
                encoding="utf-8",
            )
            legacy_diff = diff(root, scan(root), CONFIG)

            self.assertEqual(legacy_diff.behavior_changed, ["module.py:first"])
            self.assertEqual(baseline_path.read_bytes(), original)

    def test_schema1_migrates_deterministically_to_schema3(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "module.py").write_text(
                'def first() -> None:\n    """Effects:\n        pure"""\n',
                encoding="utf-8",
            )
            symbols = scan(root)
            path = root / BASELINE_PATH
            path.parent.mkdir(parents=True)
            path.write_text(
                json.dumps({"schema_version": 1, "contracts": current_contracts(symbols)}),
                encoding="utf-8",
            )

            self.assertEqual(load(root)["schema_version"], 1)
            self.assertTrue(diff(root, symbols, CONFIG).clean)
            accept(root, symbols, CONFIG)
            migrated = path.read_bytes()
            self.assertEqual(json.loads(migrated)["schema_version"], 3)
            accept(root, symbols, CONFIG)

            self.assertEqual(path.read_bytes(), migrated)

    def test_schema1_does_not_claim_signature_protection(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "module.py").write_text(
                """def first(value: int = 1) -> int:
    return value
""",
                encoding="utf-8",
            )
            symbols = scan(root)
            path = root / BASELINE_PATH
            path.parent.mkdir(parents=True)
            path.write_text(
                json.dumps({"schema_version": 1, "contracts": current_contracts(symbols)}),
                encoding="utf-8",
            )
            config = Config(
                include=(),
                exclude=(),
                require_public=False,
                crosshair_timeout=10,
                protect_signatures=True,
            )

            result = diff(root, symbols, config)

            self.assertTrue(result.signature_protection_changed)
            self.assertEqual(result.signature_changed, [])
            self.assertFalse(result.clean)

    def test_export_retarget_has_its_own_drift_category(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            package = root / "pkg"
            package.mkdir()
            (package / "__init__.py").write_text(
                """from .api import action as exposed
__all__ = ['exposed']
""",
                encoding="utf-8",
            )
            (package / "api.py").write_text(
                '''def action(value: int = 1) -> int:
    """Effects:
        pure"""
    return value
''',
                encoding="utf-8",
            )
            config = Config(
                include=(),
                exclude=(),
                require_public=False,
                crosshair_timeout=10,
                public_mode="exports",
                public_modules=("pkg",),
                protect_signatures=True,
            )
            first = discover(root, root, config)
            accept(root, first.symbols, config, first.exports)

            (package / "service.py").write_text(
                '''def action(value: int = 1) -> int:
    """Effects:
        pure"""
    return value
''',
                encoding="utf-8",
            )
            (package / "__init__.py").write_text(
                """from .service import action as exposed
__all__ = ['exposed']
""",
                encoding="utf-8",
            )
            second = discover(root, root, config)
            result = diff(root, second.symbols, config, second.exports)

            self.assertEqual(result.api_retargeted, ["pkg:exposed"])
            self.assertEqual(result.api_added, [])
            self.assertEqual(result.api_removed, [])

    def test_signature_protection_ignores_body_edits_and_reports_signature_edits(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            source = root / "module.py"
            source.write_text(
                """def first(value: int = 1) -> int:
    return value
""",
                encoding="utf-8",
            )
            config = Config(
                include=(),
                exclude=(),
                require_public=False,
                crosshair_timeout=10,
                protect_signatures=True,
            )
            first = discover(root, root, config)
            accept(root, first.symbols, config, first.exports)

            source.write_text(
                """def first(value: int = 1) -> int:
    return value + 1
""",
                encoding="utf-8",
            )
            body_edit = discover(root, root, config)
            self.assertTrue(diff(root, body_edit.symbols, config).clean)

            source.write_text(
                """def first(value: int = 2) -> int:
    return value + 1
""",
                encoding="utf-8",
            )
            signature_edit = discover(root, root, config)
            result = diff(root, signature_edit.symbols, config)

            self.assertEqual(result.signature_changed, ["module.py:first"])
            self.assertEqual(result.behavior_changed, [])
            self.assertEqual(result.effects_changed, [])

    def test_behavior_and_effect_drift_are_separate(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            source = root / "module.py"
            source.write_text(
                '''def first(value: int):
    """pre: value > 0

    Effects:
        pure"""
    return value
''',
                encoding="utf-8",
            )
            symbols = scan(root)
            accept(root, symbols, CONFIG)

            source.write_text(
                '''def first(value: int):
    """pre: value >= 0

    Effects:
        pure"""
    return value
''',
                encoding="utf-8",
            )
            behavior_edit = scan(root)
            behavior_diff = diff(root, behavior_edit, CONFIG)
            self.assertEqual(behavior_diff.behavior_changed, ["module.py:first"])
            self.assertEqual(behavior_diff.effects_changed, [])
            accept(root, behavior_edit, CONFIG)

            source.write_text(
                '''def first(value: int):
    """pre: value >= 0

    Effects:
        filesystem-read"""
    return value
''',
                encoding="utf-8",
            )
            effects_diff = diff(root, scan(root), CONFIG)
            self.assertEqual(effects_diff.behavior_changed, [])
            self.assertEqual(effects_diff.effects_changed, ["module.py:first"])


if __name__ == "__main__":
    unittest.main()
