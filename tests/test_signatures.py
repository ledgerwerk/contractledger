import tempfile
import unittest
from pathlib import Path

from contractledger.baseline import _source_identity
from contractledger.config import Config
from contractledger.contracts import discover
from contractledger.signatures import _canonical_identity

CONFIG = Config(
    include=(),
    exclude=(),
    require_public=False,
    crosshair_timeout=10,
)


class SignatureTests(unittest.TestCase):
    def discover(self, source: str):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "module.py").write_text(source, encoding="utf-8")
            return {symbol.qualname: symbol for symbol in discover(root, root, CONFIG).symbols}

    def test_signature_records_parameter_kinds_defaults_annotations_and_return(self):
        symbols = self.discover(
            """
def f(a: int, /, b: str = 'x', *args: float, flag: bool, **kwargs: object) -> list[int]:
    return [a]
"""
        )
        signature = symbols["f"].signature

        self.assertIsNotNone(signature)
        assert signature is not None
        self.assertEqual(signature.kind, "function")
        self.assertEqual(
            [(parameter.name, parameter.kind) for parameter in signature.parameters],
            [
                ("a", "positional_only"),
                ("b", "positional_or_keyword"),
                ("args", "var_positional"),
                ("flag", "keyword_only"),
                ("kwargs", "var_keyword"),
            ],
        )
        self.assertIsNone(signature.parameters[0].default)
        self.assertIsNotNone(signature.parameters[1].default)
        self.assertIsNone(signature.parameters[3].default)
        self.assertEqual(
            signature.return_annotation,
            "Subscript(value=Name(id='list', ctx=Load()), "
            "slice=Name(id='int', ctx=Load()), ctx=Load())",
        )

    def test_methods_constructors_and_relevant_decorators_are_captured(self):
        symbols = self.discover(
            """
class Example:
    def __init__(self, value: int = 0) -> None:
        self.value = value

    @classmethod
    def create(cls, value: int) -> 'Example':
        return cls(value)

    @staticmethod
    def parse(text: str) -> 'Example':
        return Example(0)

    @property
    def current(self) -> int:
        return self.value
"""
        )

        self.assertEqual(symbols["Example.__init__"].signature.kind, "method")
        self.assertEqual(symbols["Example"].signature, symbols["Example.__init__"].signature)
        self.assertEqual(symbols["Example.create"].signature.kind, "method")
        self.assertEqual(
            symbols["Example.create"].signature.decorators,
            ("Name(id='classmethod', ctx=Load())",),
        )
        self.assertEqual(
            symbols["Example.parse"].signature.decorators,
            ("Name(id='staticmethod', ctx=Load())",),
        )
        self.assertEqual(
            symbols["Example.current"].signature.decorators,
            ("Name(id='property', ctx=Load())",),
        )

    def test_formatting_only_edits_have_equal_signatures(self):
        first = self.discover("def f(value: list[int] = None) -> dict[str, int]:\n    return {}\n")
        second = self.discover(
            "def f(\n    value: list[ int ] = None,\n) -> dict[ str, int ]:\n    return {'x': 1}\n"
        )

        self.assertEqual(first["f"].signature, second["f"].signature)

    def test_signature_changes_when_defaults_or_annotations_change(self):
        first = self.discover("def f(value: int = 1) -> int:\n    return value\n")
        changed_default = self.discover("def f(value: int = 2) -> int:\n    return value\n")
        changed_annotation = self.discover("def f(value: str = 1) -> int:\n    return value\n")

        self.assertNotEqual(first["f"].signature, changed_default["f"].signature)
        self.assertNotEqual(first["f"].signature, changed_annotation["f"].signature)

    def test_expression_identity_is_stable_across_python_versions(self):
        self.assertEqual(
            _source_identity("f(x)"),
            "Expression(body=Call(func=Name(id='f', ctx=Load()), args=[Name(id='x', ctx=Load())]))",
        )
        self.assertEqual(
            _source_identity("value > 0"),
            "Expression(body=Compare(left=Name(id='value', ctx=Load()), "
            "ops=[Gt()], comparators=[Constant(value=0)]))",
        )
        self.assertEqual(
            _source_identity("f'{x}'"),
            "Expression(body=JoinedStr(values=[FormattedValue("
            "value=Name(id='x', ctx=Load()), conversion=-1)]))",
        )
        self.assertEqual(
            _source_identity("lambda q=1: q"),
            "Expression(body=Lambda(args=arguments(args=[arg(arg='q')], "
            "defaults=[Constant(value=1)]), body=Name(id='q', ctx=Load())))",
        )

    def test_expression_identity_normalizes_historical_dump_renderings(self):
        classic = (
            "Expression(body=Call(func=Name(id='f', ctx=Load()), "
            "args=[Name(id='x', ctx=Load())], keywords=[]))"
        )
        compact = (
            "Expression(body=Call(func=Name(id='f', ctx=Load()), args=[Name(id='x', ctx=Load())]))"
        )
        expected = _source_identity("f(x)")
        self.assertEqual(_canonical_identity(classic), expected)
        self.assertEqual(_canonical_identity(compact), expected)
        self.assertEqual(_canonical_identity(expected), expected)
        self.assertEqual(
            _canonical_identity("List(elts=[], ctx=Load())"),
            _canonical_identity("List(ctx=Load())"),
        )
        self.assertNotEqual(
            _source_identity("x"),
            _source_identity("Expression(body=Name(id='x', ctx=Load()))"),
        )


if __name__ == "__main__":
    unittest.main()
