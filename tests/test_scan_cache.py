import ast
import json
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from contractledger.config import load_config
from contractledger.contracts import discover
from contractledger.scan_cache import CACHE_PATH


class ScanCacheTests(unittest.TestCase):
    def test_unchanged_file_reuses_cached_symbols_and_export_surface(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "module.py").write_text(
                '''__all__ = ["work"]

def work(value: int = 2) -> int:
    """post[]: __return__ > 0

    Effects:
        pure"""
    return value
''',
                encoding="utf-8",
            )
            config = replace(load_config(root), public_mode="exports", public_modules=("module",))
            first = discover(root, root, config)
            original_parse = ast.parse

            with patch("contractledger.contracts.ast.parse", wraps=original_parse) as parse:
                second = discover(root, root, config)

        parse.assert_not_called()
        self.assertEqual(first, second)
        self.assertEqual(first.exports[0].symbol, "module:work")
        self.assertEqual(first.symbols[0].signature.parameters[0].name, "value")

    def test_changed_content_reparses_and_replaces_old_entry(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            source = root / "module.py"
            source.write_text("def first() -> int:\n    return 1\n", encoding="utf-8")
            config = load_config(root)
            discover(root, root, config)
            source.write_text("def second() -> int:\n    return 2\n", encoding="utf-8")
            original_parse = ast.parse

            with patch("contractledger.contracts.ast.parse", wraps=original_parse) as parse:
                changed = discover(root, root, config)

            entries = json.loads((root / CACHE_PATH).read_text(encoding="utf-8"))["entries"]
            # Identity canonicalization parses dump text; count module source parses only.
            source_parses = [
                call
                for call in parse.call_args_list
                if call.args and call.args[0] == source.read_text(encoding="utf-8")
            ]

        self.assertEqual(len(source_parses), 1)
        self.assertEqual([symbol.qualname for symbol in changed.symbols], ["second"])
        self.assertEqual(len(entries), 1)

    def test_deleted_source_is_removed_from_results_and_cache(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            source = root / "module.py"
            source.write_text("def first() -> int:\n    return 1\n", encoding="utf-8")
            config = load_config(root)
            discover(root, root, config)
            source.unlink()

            result = discover(root, root, config)
            entries = json.loads((root / CACHE_PATH).read_text(encoding="utf-8"))["entries"]

        self.assertEqual(result.symbols, ())
        self.assertEqual(entries, {})

    def test_configuration_change_invalidates_cached_file(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "first.py").write_text("def first():\n    pass\n", encoding="utf-8")
            (root / "second.py").write_text("def second():\n    pass\n", encoding="utf-8")
            config = load_config(root)
            discover(root, root, config)
            filtered_config = replace(config, include=("second.py",))
            original_parse = ast.parse

            with patch("contractledger.contracts.ast.parse", wraps=original_parse) as parse:
                result = discover(root, root, filtered_config)

        self.assertEqual(parse.call_count, 1)
        self.assertEqual([symbol.qualname for symbol in result.symbols], ["second"])

    def test_corrupted_cache_is_rebuilt(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "module.py").write_text("def first():\n    pass\n", encoding="utf-8")
            config = load_config(root)
            discover(root, root, config)
            cache_path = root / CACHE_PATH
            cache_data = json.loads(cache_path.read_text(encoding="utf-8"))
            cached_entry = next(iter(cache_data["entries"].values()))
            cached_entry["symbols"] = []
            cache_path.write_text(json.dumps(cache_data), encoding="utf-8")
            original_parse = ast.parse

            with patch("contractledger.contracts.ast.parse", wraps=original_parse) as parse:
                result = discover(root, root, config)
            rebuilt = json.loads((root / CACHE_PATH).read_text(encoding="utf-8"))

        self.assertEqual(parse.call_count, 1)
        self.assertTrue(result.ok)
        self.assertEqual(rebuilt["schema_version"], 1)
        self.assertEqual(len(rebuilt["entries"]), 1)
