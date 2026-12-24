from __future__ import annotations

import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from contractledger.config import Config
from contractledger.format_policy import (
    RuffLineLengths,
    parse_ruff_settings,
    physical_line_width,
    resolve_line_length,
)


def make_config(**values: object) -> Config:
    return Config(
        include=(),
        exclude=(),
        require_public=False,
        crosshair_timeout=10,
        **values,
    )


class FormatPolicyTests(unittest.TestCase):
    def test_parse_ruff_show_settings_line_lengths(self):
        settings = parse_ruff_settings(
            "linter.line_length = 100\nlinter.pycodestyle.max_line_length = 80\n"
        )

        self.assertEqual(settings, RuffLineLengths(100, 80))
        self.assertIsNone(
            parse_ruff_settings(
                "linter.line_length = 88\nlinter.pycodestyle.max_line_length = None\n"
            ).max_line_length
        )
        with self.assertRaisesRegex(ValueError, "did not include"):
            parse_ruff_settings("settings changed in this Ruff version\n")

    @unittest.skipUnless(shutil.which("ruff") is not None, "Ruff is optional")
    def test_nested_extended_ruff_config_resolves_per_source_file(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / ".ruff.toml").write_text(
                "line-length = 120\n[lint.pycodestyle]\nmax-line-length = 95\n",
                encoding="utf-8",
            )
            nested = root / "pkg"
            nested.mkdir()
            (nested / "ruff.toml").write_text(
                'extend = "../.ruff.toml"\n'
                "line-length = 100\n"
                "[lint.pycodestyle]\n"
                "max-line-length = 80\n",
                encoding="utf-8",
            )
            source = nested / "module.py"
            source.write_text("value = 1\n", encoding="utf-8")

            policy = resolve_line_length(root, source, make_config())

        self.assertEqual(policy.line_length, 80)
        self.assertEqual(policy.ruff_line_length, 100)
        self.assertEqual(policy.e501_line_length, 80)
        self.assertTrue(policy.verified)
        self.assertTrue(policy.mismatch)
        self.assertIn("stricter limit 80", policy.diagnostics[0])

    @unittest.skipUnless(shutil.which("ruff") is not None, "Ruff is optional")
    def test_ruff_config_path_and_explicit_width_overrides_are_honored(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            source = root / "module.py"
            source.write_text("value = 1\n", encoding="utf-8")
            custom_config = root / "custom.toml"
            custom_config.write_text(
                "line-length = 90\n[lint.pycodestyle]\nmax-line-length = 80\n",
                encoding="utf-8",
            )

            configured = resolve_line_length(
                root,
                source,
                make_config(ruff_config_path="custom.toml"),
            )
            overridden = resolve_line_length(
                root,
                source,
                make_config(),
                line_length_override=70,
                ruff_config_override=custom_config,
            )

        self.assertEqual(configured.line_length, 80)
        self.assertEqual(overridden.line_length, 70)
        self.assertEqual(overridden.source, "explicit+ruff")
        self.assertTrue(overridden.mismatch)

    def test_missing_ruff_uses_explicit_or_unverified_fallback(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            source = root / "module.py"
            with patch("contractledger.format_policy.shutil.which", return_value=None):
                fallback = resolve_line_length(root, source, make_config())
                explicit = resolve_line_length(
                    root,
                    source,
                    make_config(format_line_length=79),
                )

        self.assertEqual(fallback.line_length, 88)
        self.assertEqual(fallback.source, "fallback")
        self.assertFalse(fallback.verified)
        self.assertIn("Ruff is not installed", fallback.diagnostics[0])
        self.assertEqual(explicit.line_length, 79)
        self.assertEqual(explicit.source, "explicit")
        self.assertFalse(explicit.verified)

    def test_unparseable_ruff_settings_are_reported_with_actionable_fallback(self):
        result = subprocess.CompletedProcess(
            args=["ruff", "check", "--show-settings"],
            returncode=0,
            stdout="settings changed in this Ruff version",
            stderr="",
        )
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            with (
                patch("contractledger.format_policy.shutil.which", return_value="ruff"),
                patch("contractledger.format_policy.subprocess.run", return_value=result),
            ):
                policy = resolve_line_length(root, root / "module.py", make_config())

        self.assertEqual(policy.line_length, 88)
        self.assertFalse(policy.verified)
        self.assertIn("Could not parse Ruff settings", policy.diagnostics[0])

    def test_line_length_overrides_must_be_positive_integers(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            for value in (0, -1, True):
                with (
                    self.subTest(value=value),
                    self.assertRaisesRegex(ValueError, "positive integer"),
                ):
                    resolve_line_length(
                        root,
                        root / "module.py",
                        make_config(),
                        line_length_override=value,
                    )

    def test_physical_line_width_includes_indentation_prefix_and_unicode(self):
        line = "    post: é"
        self.assertEqual(physical_line_width(line), len(line))
        self.assertEqual(physical_line_width(line + "\r\n"), len(line))

    @unittest.skipUnless(shutil.which("ruff") is not None, "Ruff is optional")
    def test_unicode_width_matches_ruff_e501(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / ".ruff.toml").write_text(
                'line-length = 8\n[lint]\nselect = ["E501"]\n',
                encoding="utf-8",
            )
            source = root / "module.py"
            line = 'x = "界é"'
            source.write_text(line + "\n", encoding="utf-8")
            result = subprocess.run(
                ["ruff", "check", "--output-format", "concise", str(source)],
                cwd=root,
                capture_output=True,
                text=True,
                check=False,
            )

        self.assertEqual(physical_line_width(line), 9)
        self.assertEqual(result.returncode, 1)
        self.assertIn("Line too long (9 > 8)", result.stdout)
