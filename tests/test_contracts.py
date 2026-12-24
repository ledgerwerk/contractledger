import ast
import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from contractledger.baseline import accept, diff
from contractledger.checks import validate
from contractledger.config import Config, load_config
from contractledger.contracts import discover, parse_docstring
from contractledger.model import Clause

CONFIG = Config(
    include=(),
    exclude=(".git", ".ledger", ".venv", "__pycache__", "build", "dist", "tests"),
    require_public=False,
    crosshair_timeout=10,
)


def validate_clause(clause: str):
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        (root / "module.py").write_text(
            f'''def example(value: int) -> int:
    """{clause}"""
    return value
''',
            encoding="utf-8",
        )
        symbols = list(discover(root, root, CONFIG).symbols)
        return validate(symbols, CONFIG)


class ContractTests(unittest.TestCase):
    def test_parse_docstring(self):
        clauses, effects = parse_docstring("""
            Example.
            pre: x > 0
            post[]: __return__ > x
            Effects:
                pure
        """)
        self.assertEqual([c.kind for c in clauses], ["pre", "post[]"])
        self.assertEqual(effects, ("pure",))

    def test_parenthesized_multiline_clause_kinds_preserve_order_and_capture_names(self):
        clauses, effects = parse_docstring(
            """
            pre: (
                value > 0
            )
            post: (
                __return__ > value
            )
            post[value, count]: (
                __return__ >= value
            )
            inv: (
                self.value >= 0
            )
            raises: ValueError
            Effects:
                pure
            """
        )

        self.assertEqual(
            [clause.kind for clause in clauses],
            ["pre", "post", "post[value, count]", "inv", "raises"],
        )
        self.assertEqual(clauses[2].expression, "(\n    __return__ >= value\n)")
        self.assertEqual(clauses[2].raw, "post[value, count]: (\n    __return__ >= value\n)")
        self.assertEqual(effects, ("pure",))

    def test_multiline_parser_ignores_delimiters_in_strings_and_comments(self):
        clauses, _ = parse_docstring(
            """
            post[]: (
                __return__ == "closing ) bracket ]"
                # This comment contains } and )
                and "# not a comment" in __return__
                and __return__ == '''one
                Effects:
                two'''
            )
            """
        )

        self.assertEqual(len(clauses), 1)
        self.assertEqual(clauses[0].kind, "post[]")
        ast.parse(clauses[0].expression, mode="eval")

    def test_multiline_comprehension_and_clause_boundary_recovery(self):
        clauses, effects = parse_docstring(
            """
            pre: (
                all(
                    item > 0
                    for item in values
                )
            )
            post: (
                __return__ > 0
            )
            Effects:
                pure
            """
        )

        self.assertEqual([clause.kind for clause in clauses], ["pre", "post"])
        ast.parse(clauses[0].expression, mode="eval")
        self.assertEqual(effects, ("pure",))

        malformed, _ = parse_docstring(
            """
            pre: (
                value > 0
            post: (
                __return__ > value
            )
            """
        )
        self.assertEqual([clause.kind for clause in malformed], ["pre", "post"])
        self.assertEqual(malformed[0].expression, "(\n    value > 0")

    def test_multiline_discovery_preserves_function_and_class_scope(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "module.py").write_text(
                '''
def valid(value: int) -> int:
    """
    pre: (
        value > 0
    )
    post: (
        __return__ >= value
    )
    post[value]: (
        __return__ == value
    )
    """
    return value

class Ledger:
    """inv: (
        self.balance >= 0
    )"""
    balance: int
''',
                encoding="utf-8",
            )
            symbols = {symbol.qualname: symbol for symbol in discover(root, root, CONFIG).symbols}

        self.assertEqual(
            [clause.kind for clause in symbols["valid"].clauses],
            ["pre", "post", "post[value]"],
        )
        self.assertEqual(
            [clause.kind for clause in symbols["Ledger"].clauses],
            ["inv"],
        )
        self.assertEqual(validate(list(symbols.values()), CONFIG), [])

    def test_source_spans_map_raw_docstrings_with_crlf_and_unicode(self):
        source = (
            "class Ledger:\n"
            "    def update(self, value: int) -> int:\n"
            '        r"""\n'
            "        post: (\n"
            '            __return__ == "é")\n'
            "        Effects:\n"
            "            pure\n"
            '        """\n'
            "        return value\n"
        )
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            path = root / "module.py"
            path.write_bytes(source.replace("\n", "\r\n").encode("utf-8"))
            discover(root, root, CONFIG)
            symbols = {symbol.qualname: symbol for symbol in discover(root, root, CONFIG).symbols}

        clause = symbols["Ledger.update"].clauses[0]
        self.assertEqual(
            clause.docstring_span.to_dict(),
            {"start_line": 1, "start_column": 0, "end_line": 2, "end_column": 22},
        )
        self.assertEqual(
            clause.source_span.to_dict(),
            {
                "start_line": 4,
                "start_column": 8,
                "end_line": 5,
                "end_column": len(source.splitlines()[4]),
            },
        )
        effects_span = symbols["Ledger.update"].effects_span
        self.assertIsNotNone(effects_span)
        self.assertEqual(
            effects_span.to_dict(),
            {"start_line": 7, "start_column": 12, "end_line": 7, "end_column": 16},
        )
        self.assertEqual(symbols["Ledger.update"].to_dict()["effects_span"], effects_span.to_dict())
        self.assertEqual(
            symbols["Ledger.update"].to_dict()["clauses"][0]["source_span"],
            clause.source_span.to_dict(),
        )

    def test_source_spans_are_unavailable_for_escaped_or_adjacent_literals(self):
        source = (
            "def escaped(value: int) -> int:\n"
            '    """post: (\\n    __return__ >= value\\n)"""\n'
            "    return value\n"
            "\n"
            "def adjacent(value: int) -> int:\n"
            "    (\n"
            '        """post: (\n"""\n'
            '        """\n'
            "            __return__ >= value\n"
            "        )\n"
            '        """\n'
            "    )\n"
            "    return value\n"
        )
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "module.py").write_text(source, encoding="utf-8")
            symbols = {symbol.qualname: symbol for symbol in discover(root, root, CONFIG).symbols}

        for name in ("escaped", "adjacent"):
            clause = symbols[name].clauses[0]
            self.assertIsNotNone(clause.docstring_span)
            self.assertIsNone(clause.source_span)

    def test_invalid_multiline_finding_reports_original_clause_span(self):
        source = (
            "def broken(value: int) -> int:\n"
            '    """\n'
            "    pre: (\n"
            "        value >\n"
            "    post: (\n"
            "        __return__ >= value\n"
            "    )\n"
            '    """\n'
            "    return value\n"
        )
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "module.py").write_text(source, encoding="utf-8")
            symbols = list(discover(root, root, CONFIG).symbols)
            findings = validate(symbols, CONFIG)

        invalid = next(finding for finding in findings if finding.code == "invalid-expression")
        self.assertEqual(invalid.source_span.start_line, 3)
        self.assertEqual(invalid.source_span.start_column, 4)
        self.assertEqual(invalid.source_span.end_line, 4)
        self.assertEqual([clause.kind for clause in symbols[0].clauses], ["pre", "post"])
        self.assertEqual(symbols[0].clauses[1].source_span.start_line, 5)
        self.assertEqual(invalid.to_dict()["source_span"], invalid.source_span.to_dict())

    def test_clause_to_dict_preserves_kind(self):
        clause = Clause(kind="post[]", expression="True", raw="post[]: True")
        self.assertEqual(clause.to_dict()["kind"], clause.kind)

    def test_discovery_and_validation(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "mod.py").write_text(
                '''
def inc(x: int) -> int:
    """
    pre: x >= 0
    post[]: __return__ == x + 1
    Effects:
        pure
    """
    return x + 1
''',
                encoding="utf-8",
            )
            symbols = discover(root, root, CONFIG).symbols
            self.assertEqual(len(symbols), 1)
            self.assertEqual(symbols[0].symbol, "mod.py:inc")
            self.assertEqual(validate(symbols, CONFIG), [])

    def test_all_public_functions_have_behavior_contracts(self):
        root = Path(__file__).parents[1]
        result = discover(root, root, load_config(root))
        missing = [
            symbol.symbol
            for symbol in result.symbols
            if symbol.is_public
            and symbol.kind in ("function", "async_function")
            and not symbol.has_behavior_contract
        ]
        self.assertEqual(missing, [])

    def test_all_public_classes_have_invariants(self):
        root = Path(__file__).parents[1]
        config = load_config(root)
        result = discover(root, root, config)
        missing = [
            symbol.symbol
            for symbol in result.symbols
            if symbol.is_public
            and symbol.kind == "class"
            and not any(clause.kind == "inv" for clause in symbol.clauses)
        ]
        self.assertEqual(missing, [])
        self.assertEqual(validate(list(result.symbols), config, result.exports), [])

    def test_contract_dimensions_distinguish_effects_from_behavior(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "module.py").write_text(
                '''
def effects_only() -> None:
    """Effects:
        pure"""


def behavior_only() -> None:
    """post[]: __return__ is None"""


class EffectOnlyClass:
    """Effects:
        pure"""
''',
                encoding="utf-8",
            )
            symbols = {symbol.qualname: symbol for symbol in discover(root, root, CONFIG).symbols}

        effects_only = symbols["effects_only"]
        self.assertTrue(effects_only.has_declaration)
        self.assertTrue(effects_only.has_contract)
        self.assertTrue(effects_only.has_effect_declaration)
        self.assertFalse(effects_only.has_behavior_contract)
        self.assertFalse(effects_only.to_dict()["has_behavior_contract"])

        behavior_only = symbols["behavior_only"]
        self.assertTrue(behavior_only.has_declaration)
        self.assertTrue(behavior_only.has_behavior_contract)
        self.assertFalse(behavior_only.has_effect_declaration)

        effect_class = symbols["EffectOnlyClass"]
        self.assertTrue(effect_class.has_declaration)
        self.assertTrue(effect_class.has_effect_declaration)
        self.assertFalse(effect_class.has_behavior_contract)

    def test_invalid_expression_is_reported(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "mod.py").write_text(
                '''
def broken(x: int) -> int:
    """
    pre: x >
    """
    return x
''',
                encoding="utf-8",
            )
            findings = validate(list(discover(root, root, CONFIG).symbols), CONFIG)
            self.assertEqual(findings[0].code, "invalid-expression")

    def test_post_snapshot_syntax_duplicates_and_unknown_names(self):
        self.assertEqual(validate_clause("post[value]: __return__ >= value"), [])

        malformed = validate_clause("post[value: __return__ >= value")
        self.assertEqual([finding.code for finding in malformed], ["invalid-post-snapshot"])

        duplicate = validate_clause("post[value,value]: __return__ >= value")
        self.assertEqual([finding.code for finding in duplicate], ["duplicate-post-snapshot"])

        unknown = validate_clause("post[missing]: __return__ >= value")
        self.assertEqual(
            [(finding.code, finding.level) for finding in unknown],
            [("unknown-post-snapshot", "warning")],
        )

    def test_reserved_names_and_simple_raises_declarations_are_linted(self):
        misspelling = validate_clause("post[]: __retun__ == value")
        self.assertEqual([finding.code for finding in misspelling], ["reserved-name-typo"])

        self.assertEqual(validate_clause("raises: module.ValueError"), [])
        invalid_raises = validate_clause("raises: ValueError()")
        self.assertEqual([finding.code for finding in invalid_raises], ["invalid-raises"])
        empty_raises = validate_clause("raises:")
        self.assertEqual([finding.code for finding in empty_raises], ["empty-raises"])

    def test_baseline_detects_change(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            path = root / "mod.py"
            path.write_text(
                '''
def inc(x: int) -> int:
    """post[]: __return__ == x + 1"""
    return x + 1
''',
                encoding="utf-8",
            )
            accept(root, discover(root, root, CONFIG).symbols)
            path.write_text(
                '''
def inc(x: int) -> int:
    """post[]: __return__ >= x"""
    return x + 1
''',
                encoding="utf-8",
            )
            self.assertEqual(
                diff(root, discover(root, root, CONFIG).symbols).changed, ["mod.py:inc"]
            )

    def test_discovery_rejects_invalid_targets_and_source(self):
        with (
            tempfile.TemporaryDirectory() as td,
            tempfile.TemporaryDirectory() as outside_td,
        ):
            root = Path(td)
            missing = discover(root, root / "missing.py", CONFIG)
            self.assertEqual(missing.findings[0].code, "target-not-found")
            self.assertFalse(missing.ok)

            unsupported_path = root / "notes.txt"
            unsupported_path.write_text("not Python", encoding="utf-8")
            unsupported = discover(root, unsupported_path, CONFIG)
            self.assertEqual(unsupported.findings[0].code, "unsupported-target")

            outside_path = Path(outside_td) / "module.py"
            outside_path.write_text("def outside(): pass", encoding="utf-8")
            outside = discover(root, outside_path, CONFIG)
            self.assertEqual(outside.findings[0].code, "target-outside-root")

            syntax_path = root / "broken.py"
            syntax_path.write_text("def broken(:\n", encoding="utf-8")
            syntax = discover(root, syntax_path, CONFIG)
            self.assertEqual(syntax.findings[0].code, "source-syntax-error")
            self.assertIn("broken.py:1:", syntax.findings[0].message)

            encoding_path = root / "encoding.py"
            encoding_path.write_bytes(b"\xff")
            encoding = discover(root, encoding_path, CONFIG)
            self.assertEqual(encoding.findings[0].code, "source-unreadable")

    def test_discovery_reports_unreadable_files_and_directories(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            source = root / "module.py"
            source.write_text("def visible(): pass", encoding="utf-8")
            with patch.object(Path, "read_text", side_effect=OSError("denied")):
                unreadable_file = discover(root, source, CONFIG)
            self.assertEqual(unreadable_file.findings[0].code, "source-unreadable")

            def fail_walk(path, onerror=None):
                onerror(PermissionError(13, "Permission denied", str(path / "locked")))
                return iter(())

            with patch("contractledger.contracts.os.walk", side_effect=fail_walk):
                unreadable_directory = discover(root, root, CONFIG)
            self.assertEqual(unreadable_directory.findings[0].code, "source-unreadable")

    def test_class_invariants_visibility_and_nested_functions(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "module.py").write_text(
                '''
class Account:
    """inv: self.balance >= 0"""

    def debit(self, amount: int) -> None:
        pass

class _Private:
    """inv: self.value >= 0"""

    def public_name(self) -> None:
        pass

def outer() -> None:
    def inner() -> None:
        """Effects:\n            pure"""
        pass
''',
                encoding="utf-8",
            )
            result = discover(root, root, CONFIG)
            symbols = {symbol.qualname: symbol for symbol in result.symbols}

            self.assertEqual(symbols["Account"].kind, "class")
            self.assertEqual([clause.kind for clause in symbols["Account"].clauses], ["inv"])
            self.assertTrue(symbols["Account"].is_public)
            self.assertIn("Account.debit", symbols)
            self.assertTrue(symbols["Account.debit"].is_public)
            self.assertFalse(symbols["_Private"].is_public)
            self.assertFalse(symbols["_Private.public_name"].is_public)
            self.assertFalse(symbols["outer.inner"].is_public)

            findings = validate([symbols["Account"]], CONFIG)
            self.assertNotIn("untyped-return", [finding.code for finding in findings])

    def test_class_invariant_expression_is_validated(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "module.py").write_text(
                'class Broken:\n    """inv: self.value >"""\n', encoding="utf-8"
            )
            result = discover(root, root, CONFIG)
            findings = validate(list(result.symbols), CONFIG)
            self.assertEqual(findings[0].code, "invalid-expression")
            self.assertEqual(findings[0].symbol, "module.py:Broken")

    def test_scan_json_error_is_parseable_and_fails(self):
        from contractledger.cli import cmd_scan

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "broken.py").write_text("def broken(:\n", encoding="utf-8")
            output = io.StringIO()
            with (
                patch("contractledger.cli._root", return_value=root),
                redirect_stdout(output),
            ):
                status = cmd_scan(SimpleNamespace(path="broken.py", json=True))
            self.assertEqual(status, 1)
            data = json.loads(output.getvalue())
            self.assertFalse(data["ok"])
            self.assertEqual(data["findings"][0]["code"], "source-syntax-error")

    def test_publicness_and_symbol_order_are_deterministic(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "b.py").write_text(
                """
def public_function() -> None: pass
def _private_function() -> None: pass
class Outer:
    class Inner:
        def method(self) -> None: pass
""",
                encoding="utf-8",
            )
            (root / "a.py").write_text("def first() -> None: pass\n", encoding="utf-8")
            result = discover(root, root, CONFIG)
            symbols = {symbol.qualname: symbol for symbol in result.symbols}

            self.assertEqual(
                [(symbol.path, symbol.qualname) for symbol in result.symbols],
                [
                    ("a.py", "first"),
                    ("b.py", "public_function"),
                    ("b.py", "_private_function"),
                    ("b.py", "Outer"),
                    ("b.py", "Outer.Inner"),
                    ("b.py", "Outer.Inner.method"),
                ],
            )
            self.assertTrue(symbols["public_function"].is_public)
            self.assertFalse(symbols["_private_function"].is_public)
            self.assertTrue(symbols["Outer"].is_public)
            self.assertTrue(symbols["Outer.Inner"].is_public)
            self.assertTrue(symbols["Outer.Inner.method"].is_public)

    def test_include_and_exclude_filter_discovery(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "included.py").write_text("def selected(): pass", encoding="utf-8")
            excluded_dir = root / "tests"
            excluded_dir.mkdir()
            (excluded_dir / "excluded.py").write_text("def ignored(): pass", encoding="utf-8")
            config = Config(
                include=("included.py", "tests"),
                exclude=("tests",),
                require_public=False,
                crosshair_timeout=10,
            )

            result = discover(root, root, config)

            self.assertEqual([symbol.qualname for symbol in result.symbols], ["selected"])
            self.assertTrue(result.ok)


if __name__ == "__main__":
    unittest.main()
