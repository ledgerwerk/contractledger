import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from contractledger.baseline import BASELINE_PATH, accept
from contractledger.cli import (
    build_parser,
    cmd_baseline_accept,
    cmd_baseline_diff,
    cmd_capabilities,
    cmd_check,
    cmd_inspect,
    cmd_status,
    cmd_view,
    main,
)
from contractledger.config import load_config
from contractledger.contracts import discover
from contractledger.model import Finding
from contractledger.runners import run_basedpyright, run_crosshair
from contractledger.view import DashboardData, render_dashboard


def contract_source(name: str, effect: str = "pure") -> str:
    return f'def {name}() -> None:\n    """Effects:\n        {effect}"""\n'


def run_json_command(root: Path, command, **arguments):
    output = io.StringIO()
    with patch("contractledger.cli._root", return_value=root), redirect_stdout(output):
        status = command(SimpleNamespace(json=True, **arguments))
    return status, json.loads(output.getvalue())


class CliBaselineTests(unittest.TestCase):
    def test_baseline_commands_are_not_path_scoped(self):
        parser = build_parser()
        accept_args = parser.parse_args(["baseline", "accept"])
        diff_args = parser.parse_args(["baseline", "diff", "--json"])

        self.assertFalse(hasattr(accept_args, "path"))
        self.assertFalse(hasattr(diff_args, "path"))
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            parser.parse_args(["baseline", "accept", "module.py"])
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            parser.parse_args(["baseline", "diff", "module.py"])

    def test_targeted_check_compares_full_repository_baseline(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "a.py").write_text(contract_source("first"), encoding="utf-8")
            (root / "b.py").write_text(contract_source("second"), encoding="utf-8")
            accept(root, discover(root, root, load_config(root)).symbols)

            status, data = run_json_command(root, cmd_check, path="a.py")

        self.assertEqual(status, 0)
        self.assertTrue(data["ok"])
        self.assertEqual(data["baseline"]["removed"], [])
        self.assertTrue(data["baseline"]["clean"])

    def test_added_changed_and_removed_drift_all_block_check(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "a.py").write_text(contract_source("first"), encoding="utf-8")
            (root / "b.py").write_text(contract_source("removed"), encoding="utf-8")

            accept(root, discover(root, root, load_config(root)).symbols)
            (root / "a.py").write_text(
                contract_source("first", "filesystem-read"), encoding="utf-8"
            )
            (root / "b.py").unlink()
            (root / "c.py").write_text(contract_source("added"), encoding="utf-8")

            status, data = run_json_command(root, cmd_check, path="a.py")

        self.assertEqual(status, 1)
        self.assertFalse(data["ok"])
        self.assertEqual(
            {finding["code"] for finding in data["findings"]},
            {"baseline-added", "baseline-changed", "baseline-removed"},
        )
        self.assertCountEqual(data["baseline"]["added"], ["c.py:added"])
        self.assertCountEqual(data["baseline"]["changed"], ["a.py:first"])
        self.assertCountEqual(data["baseline"]["removed"], ["b.py:removed"])

    def test_baseline_accept_refuses_public_contract_errors(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            config_path = root / ".ledger/contractledger/config.toml"
            config_path.parent.mkdir(parents=True)
            config_path.write_text(
                """
schema_version = 1
[analysis]
include = ["module.py"]
[contracts]
require_public = true
[verification]
crosshair_timeout = 10
""",
                encoding="utf-8",
            )
            (root / "module.py").write_text("def public_api() -> None: pass\n", encoding="utf-8")
            stderr = io.StringIO()

            with (
                patch("contractledger.cli._root", return_value=root),
                redirect_stderr(stderr),
            ):
                status = cmd_baseline_accept(SimpleNamespace())

            self.assertEqual(status, 1)
            self.assertIn("missing-contract", stderr.getvalue())
            self.assertFalse((root / BASELINE_PATH).exists())

    def test_baseline_diff_and_status_keep_repository_scope(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "a.py").write_text(
                contract_source("first") + "def _private_helper() -> None: pass\n",
                encoding="utf-8",
            )
            (root / "b.py").write_text(contract_source("second"), encoding="utf-8")

            accept(root, discover(root, root, load_config(root)).symbols)
            (root / "b.py").write_text(
                contract_source("second", "filesystem-read"), encoding="utf-8"
            )

            diff_status, diff_data = run_json_command(root, cmd_baseline_diff)
            status_status, status_data = run_json_command(root, cmd_status, path="a.py")

        self.assertEqual(diff_status, 1)
        self.assertEqual(diff_data["changed"], ["b.py:second"])
        self.assertEqual(status_status, 0)
        self.assertEqual(status_data["target"], "a.py")
        self.assertEqual(status_data["baseline_scope"], "repository")
        self.assertEqual(status_data["baseline"]["changed"], ["b.py:second"])
        self.assertEqual(status_data["public_contracted"], 1)
        self.assertEqual(status_data["public_symbols"], 1)
        self.assertEqual(status_data["public_contract_coverage"], 1.0)
        self.assertEqual(status_data["all_symbol_contract_coverage"], 0.5)

    def test_inspect_success_and_unknown_symbol_use_json_envelopes(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "module.py").write_text(contract_source("first"), encoding="utf-8")

            success_status, success = run_json_command(root, cmd_inspect, symbol="module.py:first")
            missing_status, missing = run_json_command(
                root, cmd_inspect, symbol="module.py:missing"
            )

        self.assertEqual(success_status, 0)
        self.assertTrue(success["ok"])
        self.assertEqual(success["symbol"]["symbol"], "module.py:first")
        self.assertEqual(missing_status, 2)
        self.assertFalse(missing["ok"])
        self.assertEqual(missing["findings"][0]["code"], "unknown-symbol")

    def test_missing_baseline_json_is_a_structured_invocation_error(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "module.py").write_text(contract_source("first"), encoding="utf-8")

            status, data = run_json_command(root, cmd_baseline_diff)

        self.assertEqual(status, 2)
        self.assertFalse(data["ok"])
        self.assertEqual(data["findings"][0]["code"], "baseline-not-found")

    def test_capabilities_json_reports_release_semantics(self):
        output = io.StringIO()
        with redirect_stdout(output):
            status = cmd_capabilities(SimpleNamespace(json=True))
        data = json.loads(output.getvalue())

        self.assertEqual(status, 0)
        self.assertTrue(data["ok"])
        self.assertTrue(data["capabilities"]["fail_closed_discovery"])
        self.assertTrue(data["capabilities"]["class_invariants"])
        self.assertEqual(data["capabilities"]["baseline_scope"], "repository")
        self.assertTrue(data["capabilities"]["terminal_dashboard"])

    def test_config_and_baseline_domain_errors_are_json_and_have_exit_codes(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            config_path = root / ".ledger/contractledger/config.toml"
            config_path.parent.mkdir(parents=True)
            config_path.write_text("schema_version = 2\n", encoding="utf-8")
            config_output = io.StringIO()
            with (
                patch("contractledger.cli._root", return_value=root),
                patch("sys.argv", ["contractledger", "scan", "--json"]),
                redirect_stdout(config_output),
                self.assertRaises(SystemExit) as config_exit,
            ):
                main()
            config_data = json.loads(config_output.getvalue())

            config_path.unlink()
            baseline_path = root / BASELINE_PATH
            baseline_path.parent.mkdir(parents=True, exist_ok=True)
            baseline_path.write_text("{", encoding="utf-8")
            baseline_output = io.StringIO()
            with (
                patch("contractledger.cli._root", return_value=root),
                patch("sys.argv", ["contractledger", "check", "--json"]),
                redirect_stdout(baseline_output),
                self.assertRaises(SystemExit) as baseline_exit,
            ):
                main()
            baseline_data = json.loads(baseline_output.getvalue())

        self.assertEqual(config_exit.exception.code, 2)
        self.assertEqual(config_data["findings"][0]["code"], "invalid-config")
        self.assertEqual(baseline_exit.exception.code, 1)
        self.assertEqual(baseline_data["findings"][0]["code"], "invalid-baseline")

    def test_view_renders_clean_human_dashboard(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "module.py").write_text(contract_source("first"), encoding="utf-8")
            accept(root, discover(root, root, load_config(root)).symbols)
            output = io.StringIO()
            args = SimpleNamespace(path=".", width=80, no_color=True)

            with (
                patch("contractledger.cli._root", return_value=root),
                redirect_stdout(output),
            ):
                status = cmd_view(args)

        rendered = output.getvalue()
        self.assertEqual(status, 0)
        self.assertIn("ContractLedger", rendered)
        self.assertIn("Public contracts", rendered)
        self.assertIn("CLEAN", rendered)
        self.assertIn("No validation findings.", rendered)
        self.assertNotIn(chr(27), rendered)

    def test_view_surfaces_repository_baseline_drift(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "a.py").write_text(contract_source("first"), encoding="utf-8")
            (root / "b.py").write_text(contract_source("second"), encoding="utf-8")
            accept(root, discover(root, root, load_config(root)).symbols)
            (root / "b.py").write_text(
                contract_source("second", "filesystem-read"), encoding="utf-8"
            )
            output = io.StringIO()
            args = SimpleNamespace(path="a.py", width=88, no_color=True)

            with (
                patch("contractledger.cli._root", return_value=root),
                redirect_stdout(output),
            ):
                status = cmd_view(args)

        rendered = output.getvalue()
        self.assertEqual(status, 0)
        self.assertIn("DRIFT", rendered)
        self.assertIn("CHANGED b.py:second", rendered)
        self.assertIn("Target: a.py", rendered)

    def test_view_parser_exposes_dashboard_options(self):
        args = build_parser().parse_args(["view", "pkg", "--width", "100", "--no-color"])

        self.assertIs(args.func, cmd_view)
        self.assertEqual(args.path, "pkg")
        self.assertEqual(args.width, 100)
        self.assertTrue(args.no_color)


class VerifyTimeoutParserTests(unittest.TestCase):
    def test_verify_timeout_requires_positive_integer(self):
        parser = build_parser()
        self.assertEqual(parser.parse_args(["verify", "--timeout", "1"]).timeout, 1)

        for value in ("0", "-1", "not-an-integer"):
            with self.subTest(value=value), redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit) as error:
                    parser.parse_args(["verify", "--timeout", value])
            self.assertEqual(error.exception.code, 2)


class OptionalRunnerHintTests(unittest.TestCase):
    def assert_missing_tool_hint(self, runner, *arguments):
        stderr = io.StringIO()
        with (
            patch("contractledger.runners.shutil.which", return_value=None),
            redirect_stderr(stderr),
        ):
            self.assertEqual(runner(*arguments), 2)

        message = stderr.getvalue()
        self.assertIn("python -m pip install 'contractledger[verify]'", message)
        self.assertNotIn("-e '.[verify]'", message)

    def test_crosshair_missing_tool_uses_public_install_hint(self):
        self.assert_missing_tool_hint(run_crosshair, Path("target.py"), 10)

    def test_basedpyright_missing_tool_uses_public_install_hint(self):
        self.assert_missing_tool_hint(run_basedpyright, Path("target.py"))


class DashboardRenderingTests(unittest.TestCase):
    def test_dashboard_renders_coverage_and_fits_narrow_terminal(self):
        data = DashboardData(
            version="0.1.0",
            target=".",
            symbols=10,
            contracted=5,
            public_symbols=4,
            public_contracted=4,
            validation_errors=0,
            validation_warnings=0,
            findings=(),
            baseline_present=True,
            baseline_clean=True,
        )

        rendered = render_dashboard(data, width=40)
        lines = rendered.splitlines()

        self.assertIn("READY", rendered)
        self.assertIn("Public contracts", rendered)
        self.assertIn("100.0%", rendered)
        self.assertIn("No validation findings.", rendered)
        self.assertTrue(all(len(line) <= 72 for line in lines))
        self.assertEqual(len(lines[0]), 72)

    def test_dashboard_color_is_opt_in(self):
        data = DashboardData(
            version="0.1.0",
            target=".",
            symbols=0,
            contracted=0,
            public_symbols=0,
            public_contracted=0,
            validation_errors=0,
            validation_warnings=1,
            findings=(Finding("warning", "test-warning", None, "A dashboard warning."),),
            baseline_present=False,
            baseline_clean=None,
        )

        plain = render_dashboard(data, width=72)
        colored = render_dashboard(data, width=72, color=True)

        self.assertNotIn(chr(27), plain)
        self.assertIn(chr(27), colored)
        self.assertIn("test-warning", plain)
        self.assertIn("REVIEW", plain)


if __name__ == "__main__":
    unittest.main()
