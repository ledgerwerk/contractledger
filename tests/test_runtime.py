from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from contractledger.runtime import AuditObserver, reset_current_test, set_current_test

PROJECT_ROOT = Path(__file__).resolve().parents[1]


class RuntimeObservationTests(unittest.TestCase):
    def test_child_observes_temp_file_reads_and_writes_without_resource_data(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / "project with spaces"
            root.mkdir()
            (root / "test_app.py").write_text(
                "def test_file_activity(tmp_path):\n"
                "    target = tmp_path / 'private-resource.txt'\n"
                "    target.write_text('private-value', encoding='utf-8')\n"
                "    assert target.read_text(encoding='utf-8') == 'private-value'\n",
                encoding="utf-8",
            )
            report_path = Path(temporary) / "runtime-report.json"
            environment = os.environ.copy()
            environment["CONTRACTLEDGER_RUNTIME_REPORT"] = str(report_path)
            environment["PYTHONPATH"] = (
                str(PROJECT_ROOT) + os.pathsep + environment.get("PYTHONPATH", "")
            )
            completed = subprocess.run(
                [
                    sys.executable,
                    "-c",
                    "from contractledger.runtime import run_pytest_child; "
                    "raise SystemExit(run_pytest_child())",
                    "test_app.py",
                    "-q",
                ],
                cwd=root,
                env=environment,
                check=False,
                capture_output=True,
                text=True,
            )
            self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
            report = json.loads(report_path.read_text(encoding="utf-8"))

        self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
        self.assertTrue(report["complete"], report)
        self.assertEqual(report["schema_version"], 1)
        events = report["events"]
        self.assertTrue(any(event["effect"] == "filesystem-read" for event in events))
        self.assertTrue(any(event["effect"] == "filesystem-write" for event in events))
        self.assertTrue(
            all(event["test_id"] == "test_app.py::test_file_activity" for event in events)
        )
        self.assertNotIn("private-value", json.dumps(report))
        self.assertNotIn("private-resource.txt", json.dumps(report))
        self.assertNotIn(str(root), json.dumps(report))

    def test_fake_client_capability_is_not_claimed_as_observed_network_io(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "test_fake.py").write_text(
                "class FakeClient:\n"
                '    """Effects:\\n        network-read"""\n'
                "    def get(self):\n"
                '        return b"fixture"\n'
                "\n"
                "def test_fake_client():\n"
                '    assert FakeClient().get() == b"fixture"\n',
                encoding="utf-8",
            )
            report_path = root / "runtime.json"
            environment = os.environ.copy()
            environment["CONTRACTLEDGER_RUNTIME_REPORT"] = str(report_path)
            environment["PYTHONPATH"] = (
                str(PROJECT_ROOT) + os.pathsep + environment.get("PYTHONPATH", "")
            )
            completed = subprocess.run(
                [
                    sys.executable,
                    "-c",
                    "from contractledger.runtime import run_pytest_child; "
                    "raise SystemExit(run_pytest_child())",
                    "test_fake.py",
                    "-q",
                ],
                cwd=root,
                env=environment,
                check=False,
                capture_output=True,
                text=True,
            )
            self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
            report = json.loads(report_path.read_text(encoding="utf-8"))

        self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
        self.assertTrue(report["complete"], report)
        self.assertFalse(any(event["effect"].startswith("network-") for event in report["events"]))

    def test_infrastructure_events_are_not_attributed_to_a_test(self):
        with tempfile.TemporaryDirectory() as temporary:
            observer = AuditObserver(Path(temporary))
            observer.hook("open", ("not-retained", "r", None))
        report = observer.report(0)
        self.assertEqual(report["events"], [])
        self.assertGreater(report["infrastructure_events"], 0)
        self.assertTrue(report["complete"])

    def test_unattributed_events_and_buffer_overflow_make_evidence_incomplete(self):
        observer = AuditObserver(PROJECT_ROOT, maximum_events=1)
        observer.hook("open", ("not-retained", "r", None))
        token = set_current_test("tests/test_runtime.py::test_overflow")
        try:
            observer.hook("open", ("not-retained", "w+", None))
        finally:
            reset_current_test(token)
        report = observer.report(0)
        self.assertGreater(report["unattributed_events"], 0)
        self.assertTrue(report["overflow"])
        self.assertFalse(report["complete"])
        self.assertEqual(len(report["events"]), 1)

    def test_event_classification_does_not_store_arguments(self):
        with patch.object(os, "O_ACCMODE", create=True, new=None):
            self.assertEqual(
                AuditObserver._classify("open", ("secret-path", None, os.O_RDWR)),
                (("filesystem-read", "filesystem-write"), False),
            )
        self.assertEqual(
            AuditObserver._classify("socket.connect", ("secret-host",)), (("network-write",), False)
        )
        self.assertEqual(
            AuditObserver._classify("subprocess.Popen", ("secret-command",)),
            (("process-execution",), False),
        )
        self.assertEqual(
            AuditObserver._classify("open", ("secret-path", "?", None)),
            (("filesystem-read", "filesystem-write"), True),
        )
