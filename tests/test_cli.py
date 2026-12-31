import io
import json
import subprocess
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
    cmd_baseline_sync,
    cmd_capabilities,
    cmd_check,
    cmd_effects_check,
    cmd_effects_graph,
    cmd_effects_scan,
    cmd_effects_verify,
    cmd_impact,
    cmd_inspect,
    cmd_scan,
    cmd_status,
    cmd_test,
    cmd_verify,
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


def configure_baseline(root: Path, *, mode: str = "managed", require_public: bool = False) -> None:
    path = root / ".ledger/contractledger/config.toml"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        f'''schema_version = 1
[contracts]
require_public = {str(require_public).lower()}
[baseline]
mode = "{mode}"
''',
        encoding="utf-8",
    )


class CliBaselineTests(unittest.TestCase):
    def test_baseline_sync_parser_is_explicit(self):
        args = build_parser().parse_args(["baseline", "sync", "--json"])

        self.assertIs(args.func, cmd_baseline_sync)
        self.assertTrue(args.json)

    def test_impact_and_pytest_modes_parse_explicitly(self):
        impact = build_parser().parse_args(["impact", "--base", "main", "--json"])
        changed = build_parser().parse_args(
            ["test", "--changed", "--base", "main", "--", "-k", "focused"]
        )
        verify = build_parser().parse_args(["verify", "--changed", "--base", "main", "--json"])
        self.assertIs(impact.func, cmd_impact)
        self.assertEqual(impact.base, "main")
        self.assertTrue(impact.json)
        self.assertIs(changed.func, cmd_test)
        self.assertEqual(changed.mode, "changed")
        self.assertEqual(changed.base, "main")
        self.assertEqual(changed.pytest_args, ["--", "-k", "focused"])
        self.assertIs(verify.func, cmd_verify)
        self.assertTrue(verify.changed)
        self.assertEqual(verify.base, "main")

    def test_effects_commands_are_registered(self):
        scan = build_parser().parse_args(["effects", "scan", "--json"])
        check = build_parser().parse_args(["effects", "check", "--strict", "--json"])
        graph = build_parser().parse_args(["effects", "graph", "--json"])
        verify = build_parser().parse_args(
            ["effects", "verify", "--strict", "--json", "--", "tests/test_sample.py"]
        )
        self.assertIs(scan.func, cmd_effects_scan)
        self.assertIs(check.func, cmd_effects_check)
        self.assertTrue(check.strict)
        self.assertIs(graph.func, cmd_effects_graph)
        self.assertIs(verify.func, cmd_effects_verify)
        self.assertEqual(verify.pytest_args, ["--", "tests/test_sample.py"])

    def test_effect_json_is_deterministic_and_graph_paths_are_relative(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "app.py").write_text(
                "def fetch():\n"
                '    """Effects:\\n        pure"""\n'
                '    return open("resource").read()\n',
                encoding="utf-8",
            )
            first_status, first = run_json_command(root, cmd_effects_scan)
            second_status, second = run_json_command(root, cmd_effects_scan)
            graph_status, graph = run_json_command(root, cmd_effects_graph)
            strict_status, strict = run_json_command(root, cmd_effects_check, strict=True)

        self.assertEqual(first_status, 0)
        self.assertEqual(second_status, 0)
        self.assertEqual(first, second)
        self.assertEqual(first["schema_version"], 1)
        self.assertEqual(graph_status, 0)
        self.assertEqual(graph["graph"]["root"], ".")
        self.assertNotIn(str(root), json.dumps(graph))
        self.assertEqual(strict_status, 1)
        self.assertTrue(any(finding["code"] == "CL-EFFECT-001" for finding in strict["findings"]))

    def test_effect_verify_json_keeps_pytest_output_off_stdout(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "app.py").write_text(
                'def operation():\n    """Effects:\\n        filesystem-read"""\n    return None\n',
                encoding="utf-8",
            )
            stdout = io.StringIO()
            stderr = io.StringIO()

            def fake_run(_root: Path, _pytest_args: tuple[str, ...], report_path: Path):
                report_path.parent.mkdir(parents=True, exist_ok=True)
                report_path.write_text(
                    json.dumps(
                        {
                            "schema_version": 1,
                            "complete": True,
                            "pytest_exit_status": 0,
                            "overflow": False,
                            "unattributed_events": 0,
                            "infrastructure_events": 1,
                            "events": [
                                {
                                    "test_id": "tests/test_app.py::test_operation",
                                    "effect": "network-write",
                                    "event_type": "socket.connect",
                                    "source": {"path": "app.py", "line": 3},
                                    "uncertain": False,
                                    "count": 1,
                                }
                            ],
                        }
                    ),
                    encoding="utf-8",
                )
                return 0, "pytest output\\n", ""

            with (
                patch("contractledger.cli._root", return_value=root),
                patch("contractledger.cli.run_observed_pytest", side_effect=fake_run),
                redirect_stdout(stdout),
                redirect_stderr(stderr),
            ):
                args = build_parser().parse_args(["effects", "verify", "--strict", "--json"])
                status = args.func(args)
            report = json.loads(stdout.getvalue())

        self.assertEqual(status, 1)
        self.assertIn("pytest output", stderr.getvalue())
        self.assertEqual(len(report["runtime_findings"]), 1, report)
        self.assertEqual(report["runtime_findings"][0]["code"], "CL-EFFECT-004")
        self.assertEqual(report["runtime_findings"][0]["effect"], "network-write")
        self.assertNotIn(str(root), json.dumps(report))

    def test_strict_effect_verify_explains_incomplete_runtime_evidence(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "module.py").write_text("def plain():\n    return 1\n", encoding="utf-8")
            output = io.StringIO()
            stderr = io.StringIO()

            def fake_run(_root: Path, _pytest_args: tuple[str, ...], report_path: Path):
                report_path.parent.mkdir(parents=True, exist_ok=True)
                report_path.write_text(
                    json.dumps(
                        {
                            "schema_version": 1,
                            "complete": False,
                            "pytest_exit_status": 0,
                            "overflow": False,
                            "unattributed_events": 0,
                            "infrastructure_events": 0,
                            "events": [],
                        }
                    ),
                    encoding="utf-8",
                )
                return 0, "pytest ran\\n", ""

            with (
                patch("contractledger.cli._root", return_value=root),
                patch("contractledger.cli.run_observed_pytest", side_effect=fake_run),
                redirect_stdout(output),
                redirect_stderr(stderr),
            ):
                args = build_parser().parse_args(["effects", "verify", "--strict"])
                status = args.func(args)

        self.assertEqual(status, 1)
        self.assertEqual(stderr.getvalue(), "")
        self.assertIn("CL-EFFECT-005", output.getvalue())
        self.assertIn("incomplete", output.getvalue())

    def test_status_and_dashboard_report_effect_and_evidence_freshness(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "module.py").write_text("def plain():\n    return 1\n", encoding="utf-8")
            status, data = run_json_command(root, cmd_status, path=None)
            output = io.StringIO()
            with patch("contractledger.cli._root", return_value=root), redirect_stdout(output):
                view_status = cmd_view(SimpleNamespace(path=None, width=80, no_color=True))

        self.assertEqual(status, 0)
        self.assertEqual(view_status, 0)
        self.assertEqual(data["incremental_evidence"]["status"], "missing")
        self.assertIsNone(data["effect_analysis"]["observed_events"])
        self.assertIn("Effect inventory and incremental evidence", output.getvalue())
        self.assertIn("Test evidence: missing", output.getvalue())

    def test_verify_changed_targets_only_impacted_behavior_contracts(self):
        source = (
            'def alpha() -> int:\n    """post[]: __return__ >= 0"""\n    return 1\n\n'
            'def beta() -> int:\n    """post[]: __return__ >= 0"""\n    return 2\n'
        )
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / ".gitignore").write_text(".ledger/contractledger-cache/\n", encoding="utf-8")
            subprocess.run(["git", "init", "-q"], cwd=root, check=True)
            subprocess.run(
                ["git", "config", "user.email", "test@example.invalid"], cwd=root, check=True
            )
            subprocess.run(["git", "config", "user.name", "Test"], cwd=root, check=True)
            app = root / "app.py"
            app.write_text(source, encoding="utf-8")
            subprocess.run(["git", "add", "app.py", ".gitignore"], cwd=root, check=True)
            subprocess.run(["git", "commit", "-qm", "baseline"], cwd=root, check=True)
            app.write_text(source.replace("return 1", "return 3"), encoding="utf-8")
            output = io.StringIO()
            stub = {
                "status": "passed",
                "summary": {"conditions": 1},
                "conditions": [],
                "targets": [],
            }
            with (
                patch("contractledger.cli._root", return_value=root),
                patch("contractledger.cli.verify_with_cache", return_value=(stub, 0)) as verify,
                redirect_stdout(output),
            ):
                args = build_parser().parse_args(
                    ["verify", "--changed", "--base", "HEAD", "--json"]
                )
                status = args.func(args)
            report = json.loads(output.getvalue())
            self.assertEqual(status, 0)

        self.assertEqual(
            [symbol.symbol for symbol in verify.call_args.args[1]], ["app.py:alpha"], report
        )
        self.assertFalse(verify.call_args.kwargs["force_full"])
        self.assertEqual(report["incremental"]["selected_contracts"], ["app.py:alpha"])

    def test_scan_summary_is_bounded_deterministic_and_details_remain_available(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            for index in range(100):
                (root / f"module_{index:03}.py").write_text(
                    f"def function_{index}() -> int:\n    return {index}\n",
                    encoding="utf-8",
                )

            def scan_summary() -> tuple[int, str]:
                output = io.StringIO()
                with patch("contractledger.cli._root", return_value=root), redirect_stdout(output):
                    status = cmd_scan(
                        SimpleNamespace(path=None, json=True, summary=True, symbols=False)
                    )
                return status, output.getvalue()

            status, summary_output = scan_summary()
            repeated_status, repeated_output = scan_summary()
            detailed_status, detailed = run_json_command(root, cmd_scan, path=None)
            explicit_status, explicit = run_json_command(
                root, cmd_scan, path=None, summary=True, symbols=True
            )

        self.assertEqual(status, 0)
        self.assertEqual(repeated_status, 0)
        self.assertEqual(summary_output, repeated_output)
        self.assertLess(len(summary_output), 1000)
        summary = json.loads(summary_output)
        self.assertEqual(summary["summary"]["symbols"], 100)
        self.assertNotIn("symbols", summary)
        self.assertNotIn("findings", summary)
        self.assertEqual(detailed_status, 0)
        self.assertEqual(len(detailed["symbols"]), 100)
        self.assertEqual(explicit_status, 0)
        self.assertEqual(len(explicit["symbols"]), 100)

    def test_scan_summary_and_symbol_options_are_available(self):
        args = build_parser().parse_args(["scan", "--summary", "--symbols", "--json"])

        self.assertTrue(args.summary)
        self.assertTrue(args.symbols)
        self.assertTrue(args.json)

    def test_scan_filters_select_public_behavior_and_effects(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "module.py").write_text(
                '''def public_behavior() -> int:
    """post[]: __return__ >= 0"""
    return 1

def public_effects() -> None:
    """Effects:
        pure"""
    return None

def _private_behavior() -> int:
    """post[]: __return__ > 0"""
    return 1

def plain() -> None:
    return None
''',
                encoding="utf-8",
            )
            public_status, public = run_json_command(root, cmd_scan, path=None, public=True)
            behavior_status, behavior = run_json_command(root, cmd_scan, path=None, behavior=True)
            effects_status, effects = run_json_command(root, cmd_scan, path=None, effects=True)
            empty_status, empty = run_json_command(
                root, cmd_scan, path=None, behavior=True, effects=True
            )

        self.assertEqual(public_status, 0)
        self.assertEqual(
            {symbol["qualname"] for symbol in public["symbols"]},
            {"public_behavior", "public_effects", "plain"},
        )
        self.assertEqual(behavior_status, 0)
        self.assertEqual(
            {symbol["qualname"] for symbol in behavior["symbols"]},
            {"public_behavior", "_private_behavior"},
        )
        self.assertEqual(effects_status, 0)
        self.assertEqual([symbol["qualname"] for symbol in effects["symbols"]], ["public_effects"])
        self.assertEqual(empty_status, 0)
        self.assertEqual(empty["summary"]["symbols"], 0)
        self.assertEqual(empty["symbols"], [])

    def test_scan_and_inspect_filter_options_parse(self):
        scan_args = build_parser().parse_args(
            ["scan", "--public", "--behavior", "--effects", "--json"]
        )
        inspect_args = build_parser().parse_args(
            ["inspect", "module.py:function", "--signature", "--json"]
        )
        exports_args = build_parser().parse_args(
            ["inspect", "module.py:function", "--exports", "--json"]
        )

        self.assertTrue(scan_args.public)
        self.assertTrue(scan_args.behavior)
        self.assertTrue(scan_args.effects)
        self.assertTrue(inspect_args.signature)
        self.assertTrue(inspect_args.json)
        self.assertTrue(exports_args.exports)

    def test_manual_mode_refuses_baseline_sync_with_structured_error(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            status, data = run_json_command(root, cmd_baseline_sync)

        self.assertEqual(status, 2)
        self.assertFalse(data["ok"])
        self.assertEqual(data["findings"][0]["code"], "managed-baseline-disabled")
        self.assertEqual(
            data["findings"][0]["message"],
            'baseline sync requires [baseline].mode = "managed"',
        )

    def test_managed_sync_creates_missing_baseline_and_skips_clean_rewrite(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            configure_baseline(root)
            (root / "module.py").write_text(contract_source("first"), encoding="utf-8")
            first_status, first = run_json_command(root, cmd_baseline_sync)
            baseline = root / BASELINE_PATH
            original = baseline.read_bytes()
            with patch("contractledger.cli.write_snapshot") as write_snapshot:
                clean_status, clean = run_json_command(root, cmd_baseline_sync)
                self.assertEqual(baseline.read_bytes(), original)

        self.assertEqual(first_status, 0)
        self.assertTrue(first["ok"])
        self.assertTrue(first["updated"])
        self.assertFalse(first["before"]["present"])
        self.assertEqual(first["before"]["added"], ["module.py:first"])
        self.assertTrue(first["after"]["present"])
        self.assertEqual(first["after"]["schema_version"], 3)
        self.assertTrue(first["after"]["clean"])
        self.assertEqual(first["baseline_path"], ".ledger/contractledger/baseline.json")
        self.assertEqual(clean_status, 0)
        self.assertFalse(clean["updated"])
        self.assertTrue(clean["after"]["clean"])
        write_snapshot.assert_not_called()

    def test_managed_sync_updates_added_changed_and_removed_contracts(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            configure_baseline(root)
            (root / "a.py").write_text(contract_source("first"), encoding="utf-8")
            (root / "b.py").write_text(contract_source("removed"), encoding="utf-8")
            self.assertEqual(run_json_command(root, cmd_baseline_sync)[0], 0)
            (root / "a.py").write_text(
                contract_source("first", "filesystem-read"), encoding="utf-8"
            )
            (root / "b.py").unlink()
            (root / "c.py").write_text(contract_source("added"), encoding="utf-8")

            status, data = run_json_command(root, cmd_baseline_sync)

        self.assertEqual(status, 0)
        self.assertTrue(data["updated"])
        self.assertCountEqual(data["before"]["added"], ["c.py:added"])
        self.assertCountEqual(data["before"]["changed"], ["a.py:first"])
        self.assertCountEqual(data["before"]["removed"], ["b.py:removed"])
        self.assertTrue(data["after"]["clean"])

    def test_managed_sync_refuses_invalid_contract_without_overwriting_baseline(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            configure_baseline(root)
            source = root / "module.py"
            source.write_text(contract_source("first"), encoding="utf-8")
            self.assertEqual(run_json_command(root, cmd_baseline_sync)[0], 0)
            baseline = root / BASELINE_PATH
            original = baseline.read_bytes()
            source.write_text(
                'def first(value: int) -> int:\n    """post[]: value +"""\n    return value\n',
                encoding="utf-8",
            )

            status, data = run_json_command(root, cmd_baseline_sync)
            self.assertEqual(baseline.read_bytes(), original)

        self.assertEqual(status, 1)
        self.assertFalse(data["ok"])
        self.assertIn("invalid-expression", {f["code"] for f in data["findings"]})

    def test_managed_sync_requires_public_contracts(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            configure_baseline(root, require_public=True)
            (root / "module.py").write_text("def public_api() -> None: pass\n", encoding="utf-8")

            status, data = run_json_command(root, cmd_baseline_sync)
            self.assertFalse((root / BASELINE_PATH).exists())

        self.assertEqual(status, 1)
        self.assertFalse(data["ok"])
        self.assertIn("missing-contract", {finding["code"] for finding in data["findings"]})

    def test_managed_sync_does_not_overwrite_malformed_baseline(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            configure_baseline(root)
            (root / "module.py").write_text(contract_source("first"), encoding="utf-8")
            baseline = root / BASELINE_PATH
            baseline.parent.mkdir(parents=True, exist_ok=True)
            baseline.write_bytes(b"not-json")
            output = io.StringIO()
            with (
                patch("contractledger.cli._root", return_value=root),
                patch("sys.argv", ["contractledger", "baseline", "sync", "--json"]),
                redirect_stdout(output),
                self.assertRaises(SystemExit) as error,
            ):
                main()
            data = json.loads(output.getvalue())
            self.assertEqual(baseline.read_bytes(), b"not-json")

        self.assertEqual(error.exception.code, 1)
        self.assertFalse(data["ok"])
        self.assertEqual(data["findings"][0]["code"], "invalid-baseline")

    def test_managed_sync_fails_closed_on_source_discovery_errors(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            configure_baseline(root)
            source = root / "module.py"
            source.write_text(contract_source("first"), encoding="utf-8")
            self.assertEqual(run_json_command(root, cmd_baseline_sync)[0], 0)
            baseline = root / BASELINE_PATH
            original = baseline.read_bytes()
            source.write_text("def broken(:\n", encoding="utf-8")

            status, data = run_json_command(root, cmd_baseline_sync)
            self.assertEqual(baseline.read_bytes(), original)

        self.assertEqual(status, 1)
        self.assertFalse(data["ok"])

    def test_managed_sync_atomic_write_failure_preserves_baseline(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            configure_baseline(root)
            source = root / "module.py"
            source.write_text(contract_source("first"), encoding="utf-8")
            self.assertEqual(run_json_command(root, cmd_baseline_sync)[0], 0)
            baseline = root / BASELINE_PATH
            original = baseline.read_bytes()
            source.write_text(contract_source("first", "filesystem-read"), encoding="utf-8")
            output = io.StringIO()
            with (
                patch("contractledger.cli._root", return_value=root),
                patch("contractledger.baseline.os.replace", side_effect=OSError("blocked")),
                patch("sys.argv", ["contractledger", "baseline", "sync", "--json"]),
                redirect_stdout(output),
                self.assertRaises(SystemExit) as error,
            ):
                main()
            data = json.loads(output.getvalue())
            self.assertEqual(baseline.read_bytes(), original)

        self.assertEqual(error.exception.code, 2)
        self.assertFalse(data["ok"])
        self.assertEqual(data["findings"][0]["code"], "operation-failed")

    def test_check_remains_read_only_after_managed_contract_drift(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            configure_baseline(root)
            source = root / "module.py"
            source.write_text(contract_source("first"), encoding="utf-8")
            self.assertEqual(run_json_command(root, cmd_baseline_sync)[0], 0)
            baseline = root / BASELINE_PATH
            original = baseline.read_bytes()
            source.write_text(contract_source("first", "filesystem-read"), encoding="utf-8")

            status, data = run_json_command(root, cmd_check, path=".")
            self.assertEqual(baseline.read_bytes(), original)

        self.assertEqual(status, 1)
        self.assertFalse(data["ok"])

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
            {"baseline-added", "baseline-effects-changed", "baseline-removed"},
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
            configure_baseline(root)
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
        self.assertEqual(diff_data["baseline_schema_version"], 3)
        self.assertFalse(diff_data["signature_protection_available"])
        self.assertEqual(status_status, 0)
        self.assertEqual(status_data["target"], "a.py")
        self.assertEqual(status_data["baseline_scope"], "repository")
        self.assertEqual(status_data["baseline_mode"], "managed")
        self.assertEqual(status_data["baseline"]["changed"], ["b.py:second"])
        self.assertEqual(status_data["baseline"]["schema_version"], 3)
        self.assertFalse(status_data["baseline"]["signature_protection_available"])
        self.assertEqual(status_data["public_contracted"], 1)
        self.assertEqual(status_data["public_symbols"], 1)
        self.assertEqual(status_data["public_contract_coverage"], 1.0)
        self.assertEqual(status_data["public_declaration_coverage"], 1.0)
        self.assertEqual(status_data["public_effect_coverage"], 1.0)
        self.assertEqual(status_data["public_behavior_contracts"], 0)
        self.assertEqual(status_data["public_behavior_coverage"], 0.0)
        self.assertEqual(status_data["all_symbol_effect_coverage"], 0.5)
        self.assertEqual(status_data["all_symbol_behavior_coverage"], 0.0)
        self.assertEqual(status_data["all_symbol_contract_coverage"], 0.5)

    def test_quality_audit_is_nonblocking_and_tracks_invariants_and_effects_only(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "module.py").write_text(
                '''class EffectsOnly:
    """Effects:
        pure"""

def effects_only() -> None:
    """Effects:
        pure"""
    return None

def behavior_contract() -> None:
    """post[]: __return__ is None"""
    return None
''',
                encoding="utf-8",
            )

            status, data = run_json_command(root, cmd_status, path=None)

        self.assertEqual(status, 0)
        self.assertTrue(data["ok"])
        self.assertEqual(data["classes"], 1)
        self.assertEqual(data["classes_with_invariants"], 0)
        self.assertEqual(data["class_invariant_coverage"], 0.0)
        self.assertEqual(data["public_effects_only_declarations"], 2)
        self.assertEqual(data["public_effects_only_coverage"], 2 / 3)
        self.assertEqual(data["public_api_functions_without_behavior"], 1)
        self.assertEqual(data["public_postconditions_without_return"], 0)
        self.assertEqual(data["quality_audit"]["public_classes_without_invariants"], 1)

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

    def test_inspect_returns_focused_signature_and_export_data(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            api = root / "pkg/api.py"
            implementation = root / "pkg/impl.py"
            api.parent.mkdir()
            api.write_text(
                'from .impl import _function as public_func\n__all__ = ["public_func"]\n',
                encoding="utf-8",
            )
            implementation.write_text(
                "def _function(value: int = 2) -> int:\n    return value\n",
                encoding="utf-8",
            )
            config_path = root / ".ledger/contractledger/config.toml"
            config_path.parent.mkdir(parents=True)
            config_path.write_text(
                'schema_version = 1\n[contracts]\npublic_mode = "exports"\n'
                'public_modules = ["pkg.api"]\n',
                encoding="utf-8",
            )
            public_scan_status, public_scan = run_json_command(
                root, cmd_scan, path=None, public=True
            )
            signature_status, signature = run_json_command(
                root,
                cmd_inspect,
                symbol="pkg.api:public_func",
                signature=True,
            )
            exports_status, exports = run_json_command(
                root,
                cmd_inspect,
                symbol="pkg.api:public_func",
                exports=True,
            )
            missing_status, missing = run_json_command(
                root,
                cmd_inspect,
                symbol="pkg.api:missing",
                exports=True,
            )

        self.assertEqual(public_scan_status, 0)
        self.assertEqual([symbol["qualname"] for symbol in public_scan["symbols"]], ["_function"])
        self.assertEqual(signature_status, 0)
        self.assertEqual(signature["symbol"], "pkg/impl.py:_function")
        self.assertEqual(signature["signature"]["parameters"][0]["kind"], "positional_or_keyword")
        self.assertEqual(exports_status, 0)
        self.assertEqual(exports["exports"][0]["symbol"], "pkg.api:public_func")
        self.assertEqual(exports["definition"], "pkg/impl.py:_function")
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
        self.assertTrue(data["capabilities"]["contract_formatting"])
        self.assertTrue(data["capabilities"]["managed_baseline"])
        self.assertEqual(data["capabilities"]["hypothesis"], "external_optional")

    def test_verify_help_documents_backend_and_policy_options(self):
        output = io.StringIO()
        with (
            patch("sys.argv", ["contractledger", "verify", "--help"]),
            redirect_stdout(output),
            self.assertRaises(SystemExit) as raised,
        ):
            main()

        self.assertEqual(raised.exception.code, 0)
        help_text = output.getvalue()
        self.assertIn("--backend", help_text)
        self.assertIn("--policy", help_text)
        self.assertIn("strict-symbolic", help_text)
        self.assertIn("per-condition timeout", help_text)
        self.assertIn("--total-timeout", help_text)
        self.assertIn("--min-valid-examples", help_text)
        self.assertIn("--strategy-module", help_text)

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
        self.assertIn("Public surface", rendered)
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

    def test_verify_preflight_lists_candidates_without_running_crosshair(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "module.py").write_text(
                '''def pure_contract() -> int:
    """post[]: (
        __return__ >= 0
    )

    Effects:
        pure"""
    return 1

def effectful_contract() -> int:
    """post[]: __return__ >= 0

    Effects:
        filesystem-read"""
    return 1

def unclassified_contract() -> int:
    """post[]: __return__ >= 0"""
    return 1

def plain() -> None:
    return None
''',
                encoding="utf-8",
            )
            with patch("contractledger.cli.run_crosshair") as run_crosshair:
                status, data = run_json_command(root, cmd_verify, path=None, plan=True)

        run_crosshair.assert_not_called()
        self.assertEqual(status, 0)
        self.assertEqual(data["counts"], {"eligible": 1, "skipped": 2, "clause_less": 1})
        self.assertEqual(data["eligible"][0]["symbol"], "module.py:pure_contract")
        self.assertEqual(
            {item["reason"] for item in data["skipped"]},
            {"non-pure-effects", "effects-not-declared"},
        )
        self.assertEqual(data["clause_less"][0]["symbol"], "module.py:plain")

    def test_legacy_crosshair_reports_multiline_contract_as_unsupported(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "module.py").write_text(
                "def pure_contract(value: int) -> int:\n"
                '    """\n'
                "    post: (\n"
                "        __return__ >= value\n"
                "    )\n"
                "    Effects:\n"
                "        pure\n"
                '    """\n'
                "    return value + 1\n",
                encoding="utf-8",
            )
            stderr = io.StringIO()
            with (
                patch("contractledger.cli._root", return_value=root),
                patch("contractledger.cli.run_crosshair") as run_crosshair,
                redirect_stderr(stderr),
            ):
                status = cmd_verify(
                    SimpleNamespace(path="module.py", timeout=1, pure_only=False, plan=False)
                )

        self.assertEqual(status, 2)
        self.assertIn("multiline_contract_unsupported", stderr.getvalue())
        run_crosshair.assert_not_called()

    def test_pure_only_execution_passes_only_explicitly_pure_targets(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "module.py").write_text(
                '''def pure_contract() -> int:
    """post[]: __return__ >= 0

    Effects:
        pure"""
    return 1

def effectful_contract() -> int:
    """post[]: __return__ >= 0

    Effects:
        filesystem-read"""
    return 1
''',
                encoding="utf-8",
            )
            with (
                patch("contractledger.cli._root", return_value=root),
                patch("contractledger.cli.run_crosshair", return_value=0) as run_crosshair,
            ):
                status = cmd_verify(
                    SimpleNamespace(path=None, timeout=7, pure_only=True, plan=False)
                )

        self.assertEqual(status, 0)
        run_crosshair.assert_called_once_with(
            root.resolve(),
            7,
            targets=[f"{root / 'module.py'}:1"],
        )

    def test_backend_policy_and_budget_options_parse(self):
        args = build_parser().parse_args(
            [
                "verify",
                "module.py",
                "--backend",
                "auto",
                "--policy",
                "tested",
                "--total-timeout",
                "2.5",
                "--min-valid-examples",
                "12",
                "--strategy-module",
                "project.strategies",
            ]
        )

        self.assertEqual(args.backend, "auto")
        self.assertEqual(args.policy, "tested")
        self.assertEqual(args.total_timeout, 2.5)
        self.assertEqual(args.min_valid_examples, 12)
        self.assertEqual(args.strategy_modules, ["project.strategies"])

    def test_verify_json_uses_versioned_condition_report(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "module.py").write_text(
                'def f() -> bool:\n    """post: __return__"""\n    return True\n',
                encoding="utf-8",
            )
            args = build_parser().parse_args(["verify", "--json"])
            output = io.StringIO()
            report = {
                "schema_version": 2,
                "ok": True,
                "status": "passed",
                "summary": {"conditions": 1},
                "conditions": [],
                "targets": [],
            }
            with (
                patch("contractledger.cli._root", return_value=root),
                patch("contractledger.cli.verify_symbols", return_value=(report, 0)) as verify,
                redirect_stdout(output),
            ):
                status = cmd_verify(args)

        data = json.loads(output.getvalue())
        self.assertEqual(status, 0)
        self.assertEqual(data["schema_version"], 2)
        self.assertEqual(verify.call_args.kwargs["selection"], "crosshair")
        self.assertEqual(verify.call_args.kwargs["policy"], "strict-symbolic")
        self.assertEqual(verify.call_args.kwargs["backend_names"], ("crosshair",))

    def test_verify_plan_options_parse(self):
        args = build_parser().parse_args(["verify", "module.py", "--pure-only", "--plan", "--json"])

        self.assertTrue(args.pure_only)
        self.assertTrue(args.plan)
        self.assertTrue(args.json)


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
            public_behavior=1,
            public_effects=4,
            behavior=2,
            effects=5,
            classes=3,
            classes_with_invariants=1,
            public_classes=2,
            public_classes_with_invariants=1,
            public_effects_only=2,
            public_api_functions_without_behavior=3,
            public_postconditions_without_return=1,
            inferred_effects=8,
            effect_unknowns=2,
            effect_findings=3,
            observed_effects=None,
            incremental_evidence="stale",
            validation_errors=0,
            validation_warnings=0,
            findings=(),
            baseline_present=True,
            baseline_clean=True,
        )

        rendered = render_dashboard(data, width=40)
        lines = rendered.splitlines()

        self.assertIn("READY", rendered)
        self.assertIn("Public surface", rendered)
        self.assertIn("Effect inventory and incremental evidence", rendered)
        self.assertIn("Unresolved symbol pairs: 2", rendered)
        self.assertIn("Observed audit events: not run", rendered)
        self.assertIn("Test evidence: stale", rendered)
        self.assertIn("Quality audit (non-blocking)", rendered)
        self.assertIn("Class invariants", rendered)
        self.assertIn("Effects only", rendered)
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
