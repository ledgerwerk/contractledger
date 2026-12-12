import hashlib
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from contractledger.baseline import BASELINE_PATH, BaselineError, accept, diff, load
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

            with patch(
                "contractledger.baseline.os.replace", wraps=real_replace
            ) as replace:
                path = accept(root, symbols)
                replace.assert_called_once()
                self.assertEqual(replace.call_args.args[0].parent, path.parent)
                self.assertEqual(replace.call_args.args[1], path)
            first_bytes = path.read_bytes()
            self.assertEqual(json.loads(first_bytes)["schema_version"], 1)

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
                patch(
                    "contractledger.baseline.os.replace", side_effect=OSError("blocked")
                ),
                self.assertRaises(OSError),
            ):
                accept(root, symbols)

            self.assertEqual(path.read_bytes(), original)
            self.assertEqual(list(path.parent.glob(".baseline.json.*.tmp")), [])

    def test_load_returns_none_only_when_baseline_is_missing(self):
        with tempfile.TemporaryDirectory() as td:
            self.assertIsNone(load(Path(td)))

    def test_load_rejects_malformed_and_invalid_baselines(self):
        contract = {"symbol": "module.py:first", "clauses": [], "effects": ["pure"]}
        valid_fingerprint = hashlib.sha256(
            json.dumps(
                contract, sort_keys=True, separators=(",", ":"), ensure_ascii=False
            ).encode()
        ).hexdigest()
        cases = [
            ("not-json", "invalid-baseline"),
            ([], "invalid-baseline"),
            ({"schema_version": 2, "contracts": {}}, "unsupported-baseline-schema"),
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


if __name__ == "__main__":
    unittest.main()
