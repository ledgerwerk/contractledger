from __future__ import annotations

import io
import json
import stat
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from contractledger.cli import build_parser
from contractledger.config import load_config
from contractledger.contracts import discover
from contractledger.formatting import (
    FormatSourceChangedError,
    plan_format_file,
    write_format_file,
)

LONG_EXPRESSION = (
    "__return__ >= lower_bound and __return__ <= upper_bound and "
    "__return__ != excluded_value and __return__ > fallback_value"
)


def run_format(root: Path, *arguments: str) -> tuple[int, dict[str, object]]:
    output = io.StringIO()
    args = build_parser().parse_args(["format", *arguments, "--json"])
    with patch("contractledger.cli._root", return_value=root), redirect_stdout(output):
        status = args.func(args)
    return status, json.loads(output.getvalue())


def make_module(root: Path, *, newline: str = "\n") -> Path:
    path = root / "module.py"
    source = (
        f'def check(value: int) -> int:\n    """post[]: {LONG_EXPRESSION}"""\n    return value\n'
    )
    path.write_bytes(source.replace("\n", newline).encode("utf-8"))
    return path


class FormattingCliTests(unittest.TestCase):
    def test_format_through_symlinked_root(self):
        with tempfile.TemporaryDirectory() as td:
            base = Path(td).resolve()
            root = base / "project"
            root.mkdir()
            alias = base / "alias"
            alias.symlink_to(root, target_is_directory=True)
            source = make_module(alias)
            config = load_config(alias)
            scan = discover(alias, source, config)

            plan = plan_format_file(alias, source, scan.symbols, config, line_length_override=60)
            status, data = run_format(alias, "module.py", "--check", "--line-length", "60")

            self.assertEqual(plan.relative_path, "module.py")
            self.assertEqual(status, 1)
            self.assertEqual(data["files"][0]["path"], "module.py")

    def test_check_and_diff_are_read_only_and_json_is_deterministic(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            source = make_module(root)
            original = source.read_bytes()
            check_status, check = run_format(root, "module.py", "--check", "--line-length", "60")
            diff_status, diff = run_format(root, "module.py", "--diff", "--line-length", "60")
            repeated_status, repeated = run_format(
                root, "module.py", "--diff", "--line-length", "60"
            )
            final_source_bytes = source.read_bytes()

        self.assertEqual(check_status, 1)
        self.assertEqual(diff_status, 1)
        self.assertEqual(repeated_status, 1)
        self.assertEqual(final_source_bytes, original)
        self.assertEqual(diff, repeated)
        self.assertEqual(check["mode"], "check")
        self.assertEqual(diff["mode"], "diff")
        self.assertIn("+", diff["files"][0]["diff"])
        self.assertEqual(diff["files"][0]["line_length"], 60)
        self.assertTrue(
            any(finding["code"] == "contract-line-too-long" for finding in check["findings"])
        )
        finding = next(
            finding for finding in check["findings"] if finding["code"] == "contract-line-too-long"
        )
        self.assertEqual(finding["file"], "module.py")
        self.assertEqual(finding["clause_kind"], "post[]")
        self.assertEqual(finding["source_span"]["start_line"], 2)
        self.assertGreater(finding["actual_width"], finding["line_length"])
        self.assertTrue(finding["fixable"])

    def test_write_is_atomic_idempotent_and_does_not_change_baseline(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            source = make_module(root)
            original = source.read_bytes()
            baseline = root / ".ledger/contractledger/baseline.json"
            baseline.parent.mkdir(parents=True)
            baseline.write_bytes(b"manual baseline bytes\n")
            original_baseline = baseline.read_bytes()

            write_status, write = run_format(root, "module.py", "--write", "--line-length", "60")
            formatted = source.read_bytes()
            check_status, check = run_format(root, "module.py", "--check", "--line-length", "60")
            baseline_after = baseline.read_bytes()

        self.assertEqual(write_status, 0)
        self.assertTrue(write["ok"])
        self.assertEqual(write["summary"]["written_files"], 1)
        self.assertNotEqual(formatted, original)
        self.assertEqual(check_status, 0)
        self.assertTrue(check["ok"])
        self.assertEqual(baseline_after, original_baseline)
        self.assertIn(b"post[]: (", formatted)

    def test_write_preserves_crlf_and_file_mode(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            source = make_module(root, newline="\r\n")
            source.chmod(0o640)
            original_mode = stat.S_IMODE(source.stat().st_mode)

            status, data = run_format(root, "module.py", "--write", "--line-length", "60")
            formatted = source.read_bytes()
            mode = stat.S_IMODE(source.stat().st_mode)

        self.assertEqual(status, 0)
        self.assertTrue(data["ok"])
        self.assertIn(b"\r\n", formatted)
        self.assertNotIn(b"\n", formatted.replace(b"\r\n", b""))
        self.assertEqual(mode, original_mode)

    def test_unbreakable_clause_is_not_written(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            source = root / "module.py"
            original = 'def f():\n    """post[]: __return__ == "' + "x" * 80 + '"""\n    return 1\n'
            source.write_text(original, encoding="utf-8")

            status, data = run_format(root, "module.py", "--write", "--line-length", "30")
            final_source = source.read_text(encoding="utf-8")

        self.assertEqual(status, 1)
        self.assertFalse(data["ok"])
        self.assertEqual(final_source, original)
        self.assertIn("contract-unformattable", {finding["code"] for finding in data["findings"]})

    def test_long_effect_metadata_is_reported_without_rewriting(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            source = root / "module.py"
            original = 'def f():\n    """Effects:\n        filesystem-read\n    """\n    pass\n'
            source.write_text(original, encoding="utf-8")

            status, data = run_format(root, "module.py", "--write", "--line-length", "10")
            final_source = source.read_text(encoding="utf-8")

        self.assertEqual(status, 1)
        self.assertEqual(final_source, original)
        finding = next(
            finding for finding in data["findings"] if finding["clause_kind"] == "Effects"
        )
        self.assertEqual(finding["code"], "contract-unformattable")
        self.assertEqual(finding["source_span"]["start_line"], 3)
        self.assertFalse(finding["fixable"])

    def test_strict_unresolved_policy_fails_without_writing(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            source = make_module(root)
            original = source.read_bytes()
            config_path = root / ".ledger/contractledger/config.toml"
            config_path.parent.mkdir(parents=True)
            config_path.write_text(
                "schema_version = 1\n[formatting]\nstrict = true\n", encoding="utf-8"
            )
            with patch("contractledger.format_policy.shutil.which", return_value=None):
                status, data = run_format(root, "module.py", "--write", "--line-length", "60")
            final_source_bytes = source.read_bytes()

        self.assertEqual(status, 2)
        self.assertFalse(data["ok"])
        self.assertEqual(final_source_bytes, original)
        self.assertIn("format-policy-unresolved", {finding["code"] for finding in data["findings"]})

    def test_symlink_target_is_refused(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            source = make_module(root)
            link = root / "link.py"
            link.symlink_to(source)
            original = source.read_bytes()

            status, data = run_format(root, "link.py", "--write", "--line-length", "60")
            final_source_bytes = source.read_bytes()

        self.assertEqual(status, 2)
        self.assertEqual(final_source_bytes, original)
        self.assertIn(
            "format-symlink-unsupported", {finding["code"] for finding in data["findings"]}
        )

    def test_general_python_long_lines_are_not_formatted(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            source = root / "module.py"
            source.write_text("value = '" + "x" * 100 + "'\n", encoding="utf-8")
            original = source.read_bytes()

            status, data = run_format(root, "module.py", "--check", "--line-length", "30")
            final_source_bytes = source.read_bytes()

        self.assertEqual(status, 0)
        self.assertTrue(data["ok"])
        self.assertEqual(final_source_bytes, original)
        self.assertEqual(data["files"], [])

    def test_source_change_after_planning_is_not_overwritten(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            source = make_module(root)
            scan = discover(root, source, load_config(root))
            plan = plan_format_file(
                root, source, scan.symbols, load_config(root), line_length_override=60
            )
            source.write_text("changed by another process\n", encoding="utf-8")

            with self.assertRaises(FormatSourceChangedError):
                write_format_file(plan)
            final_source = source.read_text(encoding="utf-8")

        self.assertEqual(final_source, "changed by another process\n")

    def test_format_modes_are_mutually_exclusive_and_check_is_default(self):
        parser = build_parser()
        default_args = parser.parse_args(["format", "module.py"])
        self.assertFalse(default_args.write)
        self.assertFalse(default_args.diff)
        self.assertFalse(default_args.check)

        with self.assertRaises(SystemExit) as error:
            parser.parse_args(["format", "--check", "--write"])
        self.assertEqual(error.exception.code, 2)

    def test_multiple_paths_have_deterministic_file_order(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            template = make_module(root)
            content = template.read_bytes()
            template.unlink()
            (root / "b.py").write_bytes(content)
            (root / "a.py").write_bytes(content)

            status, data = run_format(root, "b.py", "a.py", "--check", "--line-length", "60")

        self.assertEqual(status, 1)
        self.assertEqual([entry["path"] for entry in data["files"]], ["a.py", "b.py"])

    def test_atomic_replace_failure_keeps_original_and_cleans_temporary_file(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            source = make_module(root)
            original = source.read_bytes()
            scan = discover(root, source, load_config(root))
            plan = plan_format_file(
                root, source, scan.symbols, load_config(root), line_length_override=60
            )

            with (
                patch("contractledger.formatting.os.replace", side_effect=OSError("blocked")),
                self.assertRaisesRegex(OSError, "blocked"),
            ):
                write_format_file(plan)
            final_source = source.read_bytes()
            temporary_files = list(root.glob(".module.py.*"))

        self.assertEqual(final_source, original)
        self.assertEqual(temporary_files, [])

    def test_formatter_refuses_candidate_that_changes_contract_identity(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            source = make_module(root)
            with patch(
                "contractledger.formatting.wrap_contract_expression",
                side_effect=lambda expression, *, prefix, **kwargs: prefix + "(False)",
            ):
                scan = discover(root, source, load_config(root))
                plan = plan_format_file(
                    root,
                    source,
                    scan.symbols,
                    load_config(root),
                    line_length_override=60,
                )

        self.assertFalse(plan.changed)
        self.assertTrue(plan.blocking)
        self.assertIn("unsafe-format-rewrite", {diagnostic.code for diagnostic in plan.diagnostics})
