import sys
import tempfile
import unittest
from pathlib import Path

import contractledger.config as config_module
from contractledger.config import CONFIG_PATH, ConfigError, load_config


class ConfigTests(unittest.TestCase):
    def test_toml_parser_matches_python_version(self):
        expected = "tomli" if sys.version_info < (3, 11) else "tomllib"
        self.assertEqual(config_module.tomllib.__name__, expected)

    def test_missing_config_uses_defaults(self):
        with tempfile.TemporaryDirectory() as td:
            config = load_config(Path(td))

        self.assertEqual(config.include, ())
        self.assertIn("tests", config.exclude)
        self.assertFalse(config.require_public)
        self.assertEqual(config.crosshair_timeout, 10)
        self.assertEqual(config.baseline_mode, "manual")
        self.assertEqual(config.public_mode, "names")
        self.assertEqual(config.public_modules, ())
        self.assertFalse(config.protect_signatures)
        self.assertEqual(config.effects_mode, "warn")
        self.assertEqual(config.effects_vocabulary, "standard")
        self.assertEqual(config.effects_allow, ())
        self.assertFalse(config.effects_require_declarations)
        self.assertEqual(config.format_line_length, "auto")
        self.assertFalse(config.format_strict)
        self.assertIsNone(config.ruff_config_path)

    def test_valid_config_is_loaded(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            path = root / CONFIG_PATH
            path.parent.mkdir(parents=True)
            path.write_text(
                """
schema_version = 1
[analysis]
include = ["contractledger"]
exclude = ["tests"]
[contracts]
require_public = true
public_mode = "exports"
public_modules = ["pkg.api.*", "pkg.errors"]
[formatting]
line_length = 79
strict = true
ruff_config = "ruff.toml"
[verification]
crosshair_timeout = 4
[effects]
mode = "strict"
vocabulary = "standard"
allow = ["project-specific-effect"]
require_declarations = true
""",
                encoding="utf-8",
            )

            config = load_config(root)

        self.assertEqual(config.include, ("contractledger",))
        self.assertEqual(config.exclude, ("tests",))
        self.assertTrue(config.require_public)
        self.assertEqual(config.public_mode, "exports")
        self.assertEqual(config.public_modules, ("pkg.api.*", "pkg.errors"))
        self.assertTrue(config.protect_signatures)
        self.assertEqual(config.crosshair_timeout, 4)
        self.assertEqual(config.format_line_length, 79)
        self.assertTrue(config.format_strict)
        self.assertEqual(config.ruff_config_path, "ruff.toml")
        self.assertEqual(config.effects_mode, "strict")
        self.assertEqual(config.effects_vocabulary, "standard")
        self.assertEqual(config.effects_allow, ("project-specific-effect",))
        self.assertTrue(config.effects_require_declarations)

    def test_explicit_baseline_modes_are_loaded(self):
        for mode in ("manual", "managed"):
            with self.subTest(mode=mode), tempfile.TemporaryDirectory() as td:
                root = Path(td)
                path = root / CONFIG_PATH
                path.parent.mkdir(parents=True)
                path.write_text(
                    f'schema_version = 1\n[baseline]\nmode = "{mode}"\n',
                    encoding="utf-8",
                )

                self.assertEqual(load_config(root).baseline_mode, mode)

    def test_wrong_schema_and_section_types_are_rejected(self):
        invalid_configs = [
            ("schema_version = 2\n", "Unsupported config schema_version"),
            (
                "schema_version = 1\nanalysis = 1\n",
                r"\[analysis\] must be a TOML table",
            ),
            (
                "schema_version = 1\ncontracts = 1\n",
                r"\[contracts\] must be a TOML table",
            ),
            (
                "schema_version = 1\nverification = 1\n",
                r"\[verification\] must be a TOML table",
            ),
            (
                "schema_version = 1\nbaseline = 1\n",
                r"\[baseline\] must be a TOML table",
            ),
            (
                "schema_version = 1\neffects = 1\n",
                r"\[effects\] must be a TOML table",
            ),
        ]
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            path = root / CONFIG_PATH
            path.parent.mkdir(parents=True)
            for contents, expected in invalid_configs:
                with self.subTest(contents=contents):
                    path.write_text(contents, encoding="utf-8")
                    with self.assertRaisesRegex(ConfigError, expected):
                        load_config(root)

    def test_wrong_field_types_are_rejected(self):
        invalid_configs = [
            ('schema_version = 1\n[analysis]\ninclude = "pkg"\n', "analysis.include"),
            ("schema_version = 1\n[analysis]\ninclude = [1]\n", "analysis.include"),
            ("schema_version = 1\n[analysis]\nexclude = 1\n", "analysis.exclude"),
            (
                'schema_version = 1\n[contracts]\nrequire_public = "yes"\n',
                "contracts.require_public",
            ),
            (
                "schema_version = 1\n[verification]\ncrosshair_timeout = true\n",
                "crosshair_timeout",
            ),
            (
                "schema_version = 1\n[verification]\ncrosshair_timeout = 1.5\n",
                "crosshair_timeout",
            ),
            (
                "schema_version = 1\n[baseline]\nmode = 1\n",
                "baseline.mode must be",
            ),
            (
                "schema_version = 1\n[baseline]\nmode = true\n",
                "baseline.mode must be",
            ),
            (
                'schema_version = 1\n[baseline]\nmode = "automatic"\n',
                "baseline.mode must be",
            ),
            (
                'schema_version = 1\n[contracts]\npublic_mode = "unknown"\n',
                "contracts.public_mode",
            ),
            (
                """schema_version = 1
[contracts]
protect_signatures = 1
""",
                "contracts.protect_signatures",
            ),
            (
                'schema_version = 1\n[contracts]\npublic_modules = "pkg"\n',
                "contracts.public_modules",
            ),
            (
                'schema_version = 1\n[contracts]\npublic_mode = "exports"\npublic_modules = []\n',
                "must not be empty",
            ),
        ]
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            path = root / CONFIG_PATH
            path.parent.mkdir(parents=True)
            for contents, expected in invalid_configs:
                with self.subTest(contents=contents):
                    path.write_text(contents, encoding="utf-8")
                    with self.assertRaisesRegex(ConfigError, expected):
                        load_config(root)

    def test_invalid_effect_settings_are_rejected(self):
        cases = [
            ('mode = "strictish"', "effects.mode"),
            ('vocabulary = "custom"', "effects.vocabulary"),
            ('allow = "project-effect"', "effects.allow"),
            ('allow = ["bad_name"]', "lowercase kebab-case"),
            ('require_declarations = "yes"', "effects.require_declarations"),
        ]
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            path = root / CONFIG_PATH
            path.parent.mkdir(parents=True)
            for setting, expected in cases:
                with self.subTest(setting=setting):
                    path.write_text(
                        f"""schema_version = 1
[effects]
{setting}
""",
                        encoding="utf-8",
                    )
                    with self.assertRaisesRegex(ConfigError, expected):
                        load_config(root)

    def test_invalid_formatting_settings_are_rejected(self):
        cases = [
            ("line_length = 0", "positive integer"),
            ("line_length = true", "positive integer"),
            ('line_length = "88"', "positive integer"),
            ('strict = "true"', "formatting.strict"),
            ('ruff_config = ""', "non-empty path string"),
        ]
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            path = root / CONFIG_PATH
            path.parent.mkdir(parents=True)
            for setting, expected in cases:
                with self.subTest(setting=setting):
                    path.write_text(
                        f"schema_version = 1\n[formatting]\n{setting}\n",
                        encoding="utf-8",
                    )
                    with self.assertRaisesRegex(ConfigError, expected):
                        load_config(root)

    def test_zero_and_negative_timeout_are_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            path = root / CONFIG_PATH
            path.parent.mkdir(parents=True)
            for timeout in (0, -1):
                with self.subTest(timeout=timeout):
                    path.write_text(
                        f"schema_version = 1\n[verification]\ncrosshair_timeout = {timeout}\n",
                        encoding="utf-8",
                    )
                    with self.assertRaisesRegex(ConfigError, "positive integer"):
                        load_config(root)

    def test_malformed_toml_is_a_config_error(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            path = root / CONFIG_PATH
            path.parent.mkdir(parents=True)
            path.write_text("schema_version = [", encoding="utf-8")

            with self.assertRaisesRegex(ConfigError, "Could not read config"):
                load_config(root)


if __name__ == "__main__":
    unittest.main()
