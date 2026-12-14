import tempfile
import unittest
from pathlib import Path

from contractledger.checks import validate
from contractledger.config import Config
from contractledger.contracts import discover


def findings_for(effect_text: str, *, mode: str = "warn", allow: tuple[str, ...] = ()):
    config = Config(
        include=(),
        exclude=(),
        require_public=False,
        crosshair_timeout=10,
        effects_mode=mode,
        effects_allow=allow,
    )
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        (root / "module.py").write_text(
            f'''def example() -> None:
    """Effects:
{effect_text}"""
    pass
''',
            encoding="utf-8",
        )
        result = discover(root, root, config)
        return validate(list(result.symbols), config, result.exports)


class EffectPolicyTests(unittest.TestCase):
    def test_standard_effect_names_are_accepted(self):
        findings = findings_for("        filesystem-read\n        system-time\n")

        self.assertEqual(findings, [])

    def test_unknown_effect_warns_or_errors_by_policy(self):
        warning = findings_for("        project-mystery\n")
        error = findings_for("        project-mystery\n", mode="strict")

        self.assertEqual(
            [(finding.code, finding.level) for finding in warning],
            [("unknown-effect", "warning")],
        )
        self.assertEqual(
            [(finding.code, finding.level) for finding in error],
            [("unknown-effect", "error")],
        )

    def test_known_alias_is_noncanonical_under_both_policies(self):
        warning = findings_for("        random\n")
        error = findings_for("        random\n", mode="strict")

        self.assertEqual(
            [(finding.code, finding.level) for finding in warning],
            [("noncanonical-effect", "warning")],
        )
        self.assertEqual(
            [(finding.code, finding.level) for finding in error],
            [("noncanonical-effect", "error")],
        )
        self.assertIn("system-random", warning[0].message)

    def test_project_extension_is_accepted_when_explicitly_allowed(self):
        findings = findings_for(
            "        project-specific-effect\n",
            mode="strict",
            allow=("project-specific-effect",),
        )

        self.assertEqual(findings, [])

    def test_pure_conflict_remains_an_error(self):
        findings = findings_for("        pure\n        filesystem-read\n")

        self.assertEqual(
            [(finding.code, finding.level) for finding in findings],
            [("conflicting-effects", "error")],
        )


if __name__ == "__main__":
    unittest.main()
