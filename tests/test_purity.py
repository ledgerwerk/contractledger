import tempfile
import unittest
from pathlib import Path

from contractledger.checks import validate
from contractledger.config import Config
from contractledger.contracts import discover


def findings_for(source: str, *, effects_mode: str = "warn"):
    config = Config(
        include=(),
        exclude=(),
        require_public=False,
        crosshair_timeout=10,
        effects_mode=effects_mode,
    )
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        (root / "module.py").write_text(source, encoding="utf-8")
        result = discover(root, root, config)
        return validate(list(result.symbols), config, result.exports)


class PurityChecksTests(unittest.TestCase):
    def test_pure_method_that_assigns_self_fields_is_rejected(self):
        findings = findings_for(
            '''class Recorder:
    def note_error(self, status: str) -> None:
        """Effects:
            pure"""
        self.status = status
        self.exit_code = 1
'''
        )

        self.assertEqual(
            [(finding.code, finding.level) for finding in findings],
            [("pure-mutates-self", "error")],
        )

    def test_pure_constructor_assignments_are_initialization(self):
        findings = findings_for(
            '''class Recorder:
    def __init__(self, status: str) -> None:
        """Effects:
            pure"""
        self.status = status
'''
        )

        self.assertEqual(findings, [])

    def test_pure_global_assignment_is_rejected(self):
        findings = findings_for(
            '''STATE = 0

def update() -> None:
    """Effects:
        pure"""
    global STATE
    STATE = 1
'''
        )

        self.assertEqual(
            [(finding.code, finding.level) for finding in findings],
            [("pure-writes-global", "error")],
        )

    def test_known_effectful_calls_are_warnings_even_in_strict_mode(self):
        findings = findings_for(
            '''def write_message() -> None:
    """Effects:
        pure"""
    print("message")
''',
            effects_mode="strict",
        )

        self.assertEqual(
            [(finding.code, finding.level) for finding in findings],
            [("pure-calls-known-effectful-symbol", "warning")],
        )

    def test_unknown_calls_and_nested_mutations_are_not_claimed_as_proof(self):
        findings = findings_for(
            '''def wrapper(self) -> None:
    """Effects:
        pure"""
    external_call()
    def mutate_later() -> None:
        self.value = 1
'''
        )

        self.assertEqual(findings, [])


if __name__ == "__main__":
    unittest.main()
