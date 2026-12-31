from __future__ import annotations

import json
import tempfile
import threading
import unittest
from dataclasses import replace
from pathlib import Path

from contractledger.analysis import analyze_sources
from contractledger.evidence import load_evidence, record_test_run


class EvidenceStoreTests(unittest.TestCase):
    def test_coverage_contexts_map_to_symbols_and_complete_learning(self):
        try:
            from coverage import CoverageData
        except ImportError:
            self.skipTest("Coverage.py is an optional incremental dependency")
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "module.py"
            source.write_text("def leaf():\n    return 1\n", encoding="utf-8")
            test = root / "tests/test_module.py"
            test.parent.mkdir()
            test.write_text("def test_leaf():\n    pass\n", encoding="utf-8")
            graph = analyze_sources({"module.py": source.read_text(encoding="utf-8")}, root=root)
            coverage_path = root / ".coverage.run"
            data = CoverageData(basename=str(coverage_path))
            data.set_context("tests/test_module.py::test_leaf|run")
            data.add_lines({str(source): {2}, str(test): {1}})
            data.write()
            manifest = root / "manifest.json"
            manifest.write_text(
                json.dumps(
                    {
                        "schema_version": 1,
                        "collected": ["tests/test_module.py::test_leaf"],
                        "deselected": [],
                        "phases": {"tests/test_module.py::test_leaf": {"call": "passed"}},
                        "exit_status": 0,
                        "complete": True,
                    }
                ),
                encoding="utf-8",
            )

            recorded, status = record_test_run(
                root,
                graph,
                manifest,
                coverage_path,
                run_id="run-1",
                mode="learn",
                full_selection=True,
            )
            evidence = load_evidence(root)
            self.assertTrue(recorded)
            self.assertEqual(status, "complete")
            self.assertIsNotNone(evidence)
            self.assertTrue(evidence["learning_complete"])
            self.assertIn(
                "module:leaf#function:0",
                evidence["tests"]["tests/test_module.py::test_leaf"]["symbols"],
            )

    def test_registry_or_environment_change_discards_old_test_mapping(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            graph = analyze_sources({"module.py": "def leaf():\n    return 1\n"}, root=root)
            first_manifest = _manifest(root, "test_first")
            record_test_run(
                root,
                graph,
                first_manifest,
                None,
                run_id="run-1",
                mode="learn",
                full_selection=True,
            )
            changed_graph = replace(graph, registry_fingerprint="changed-registry")
            second_manifest = _manifest(root, "test_second")
            record_test_run(
                root,
                changed_graph,
                second_manifest,
                None,
                run_id="run-2",
                mode="learn",
                full_selection=True,
            )
            evidence = load_evidence(root)
            self.assertEqual(set(evidence["tests"]), {"test_second"})
            self.assertFalse(evidence["learning_complete"])

    def test_concurrent_writers_commit_complete_sqlite_snapshots(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            graph = analyze_sources({"module.py": "def leaf():\n    return 1\n"}, root=root)
            manifests = [_manifest(root, f"test_{index}") for index in range(2)]
            results: list[tuple[bool, str]] = []
            workers = [
                threading.Thread(
                    target=lambda index=index: results.append(
                        record_test_run(
                            root,
                            graph,
                            manifests[index],
                            None,
                            run_id=f"run-{index}",
                            mode="changed",
                            full_selection=False,
                        )
                    )
                )
                for index in range(2)
            ]
            for worker in workers:
                worker.start()
            for worker in workers:
                worker.join()
            evidence = load_evidence(root)
            self.assertEqual(len(results), 2)
            self.assertTrue(all(result[0] for result in results))
            self.assertEqual(set(evidence["tests"]), {"test_0", "test_1"})
            self.assertEqual(len(evidence["runs"]), 2)

    def test_corrupt_database_is_not_accepted_as_evidence(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            path = root / ".ledger/contractledger/evidence.sqlite3"
            path.parent.mkdir(parents=True)
            path.write_text("not sqlite", encoding="utf-8")
            self.assertIsNone(load_evidence(root))


def _manifest(root: Path, nodeid: str) -> Path:
    path = root / f"{nodeid}.json"
    path.write_text(
        json.dumps(
            {
                "schema_version": 1,
                "collected": [nodeid],
                "deselected": [],
                "phases": {nodeid: {"call": "passed"}},
                "exit_status": 0,
                "complete": True,
            }
        ),
        encoding="utf-8",
    )
    return path


if __name__ == "__main__":
    unittest.main()
