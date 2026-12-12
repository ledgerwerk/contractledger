import tempfile
import unittest
from pathlib import Path

from contractledger.baseline import accept, diff
from contractledger.checks import validate
from contractledger.config import Config
from contractledger.contracts import discover, parse_docstring

CONFIG = Config(
    include=(),
    exclude=(".git", ".ledger", ".venv", "__pycache__", "build", "dist", "tests"),
    require_public=False,
    crosshair_timeout=10,
)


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
            symbols = discover(root, root, CONFIG)
            self.assertEqual(len(symbols), 1)
            self.assertEqual(symbols[0].symbol, "mod.py:inc")
            self.assertEqual(validate(symbols, CONFIG), [])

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
            findings = validate(discover(root, root, CONFIG), CONFIG)
            self.assertEqual(findings[0].code, "invalid-expression")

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
            accept(root, discover(root, root, CONFIG))
            path.write_text(
                '''
def inc(x: int) -> int:
    """post[]: __return__ >= x"""
    return x + 1
''',
                encoding="utf-8",
            )
            self.assertEqual(
                diff(root, discover(root, root, CONFIG)).changed, ["mod.py:inc"]
            )


if __name__ == "__main__":
    unittest.main()
