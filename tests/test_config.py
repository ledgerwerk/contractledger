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
[verification]
crosshair_timeout = 4
""",
                encoding="utf-8",
            )

            config = load_config(root)

        self.assertEqual(config.include, ("contractledger",))
        self.assertEqual(config.exclude, ("tests",))
        self.assertTrue(config.require_public)
        self.assertEqual(config.crosshair_timeout, 4)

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
