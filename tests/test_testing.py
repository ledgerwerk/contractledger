from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from contractledger.testing import build_pytest_command, run_pytest


class PytestRunnerTests(unittest.TestCase):
    def test_all_mode_forwards_pytest_arguments_without_testmon(self):
        command = build_pytest_command(
            Path("/repo"),
            "all",
            ("tests/test_sample.py::test_case", "-q"),
            has_testmon=False,
            has_testmon_data=False,
        )
        self.assertEqual(command.argv[-2:], ("tests/test_sample.py::test_case", "-q"))
        self.assertFalse(command.uses_testmon)

    def test_learning_falls_back_without_plugin_and_rejects_selectors(self):
        missing = build_pytest_command(
            Path("/repo"), "learn", has_testmon=False, has_testmon_data=False
        )
        selected = build_pytest_command(
            Path("/repo"), "learn", ("-k", "focused"), has_testmon=True, has_testmon_data=False
        )
        self.assertIsNotNone(missing.argv)
        self.assertFalse(missing.uses_testmon)
        self.assertIn("full-suite", missing.fallback_reason or "")
        self.assertIsNone(selected.argv)
        self.assertIn("full suite", selected.error or "")

    def test_changed_mode_learns_when_missing_evidence_and_selects_when_present(self):
        first = build_pytest_command(
            Path("/repo"), "changed", has_testmon=True, has_testmon_data=False
        )
        later = build_pytest_command(
            Path("/repo"), "changed", has_testmon=True, has_testmon_data=True, has_pytest_cov=True
        )
        self.assertIn("--testmon-noselect", first.argv or ())
        self.assertIn("full suite", first.fallback_reason or "")
        self.assertIn("--testmon", later.argv or ())
        self.assertNotIn("--testmon-noselect", later.argv or ())
        self.assertIn("--testmon-nocollect", later.argv or ())

    def test_changed_mode_falls_back_when_plugin_missing_or_pytest_selectors_exist(self):
        missing = build_pytest_command(
            Path("/repo"), "changed", has_testmon=False, has_testmon_data=True
        )
        selected = build_pytest_command(
            Path("/repo"), "changed", ("-k", "focused"), has_testmon=True, has_testmon_data=True
        )
        self.assertFalse(missing.uses_testmon)
        self.assertIn("full suite", missing.fallback_reason or "")
        self.assertFalse(selected.uses_testmon)
        self.assertEqual(selected.argv[-2:], ("-k", "focused"))

    def test_learning_separates_testmon_and_coverage_passes(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            with (
                patch("contractledger.testing.testmon_available", return_value=True),
                patch("contractledger.testing.pytest_cov_available", return_value=True),
                patch("contractledger.testing.subprocess.call", side_effect=[0, 0]) as call,
            ):
                status, command = run_pytest(root, "learn")

        self.assertEqual(status, 0)
        self.assertTrue(command.uses_testmon)
        self.assertEqual(call.call_count, 2)
        testmon_argv = call.call_args_list[0].args[0]
        coverage_argv = call.call_args_list[1].args[0]
        self.assertIn("--testmon-noselect", testmon_argv)
        self.assertNotIn("--cov-context=test", testmon_argv)
        self.assertNotIn("--testmon", coverage_argv)
        self.assertIn("--cov-context=test", coverage_argv)
        self.assertIn("contractledger.pytest_plugin", coverage_argv)

    def test_pytest_exit_codes_and_signal_status_are_preserved(self):
        with (
            patch("contractledger.testing.testmon_available", return_value=False),
            patch("contractledger.testing.subprocess.call", return_value=5) as call,
        ):
            status, command = run_pytest(Path("/repo"), "all")
        self.assertEqual(status, 5)
        self.assertEqual(call.call_args.kwargs["cwd"], Path("/repo"))
        self.assertFalse(command.uses_testmon)
        with (
            patch("contractledger.testing.testmon_available", return_value=False),
            patch("contractledger.testing.subprocess.call", return_value=-9),
        ):
            status, _ = run_pytest(Path("/repo"), "all")
        self.assertEqual(status, 137)


if __name__ == "__main__":
    unittest.main()
