from __future__ import annotations

import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from contractledger.analysis import analyze_project
from contractledger.impact import plan_impact


class ImpactPlannerTests(unittest.TestCase):
    def _repository(self) -> tuple[Path, dict[str, str]]:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        root = Path(temporary.name)
        subprocess.run(["git", "init", "-q"], cwd=root, check=True)
        subprocess.run(
            ["git", "config", "user.email", "test@example.invalid"], cwd=root, check=True
        )
        subprocess.run(["git", "config", "user.name", "Test"], cwd=root, check=True)
        tests = root / "tests"
        tests.mkdir()
        (root / "app.py").write_text(
            "def leaf():\n    return 1\n\ndef other():\n    return 2\n", encoding="utf-8"
        )
        (tests / "test_app.py").write_text(
            "from app import leaf, other\n\n"
            "def test_leaf():\n    assert leaf() == 1\n\n"
            "def test_other():\n    assert other() == 2\n",
            encoding="utf-8",
        )
        subprocess.run(["git", "add", "."], cwd=root, check=True)
        subprocess.run(["git", "commit", "-qm", "base"], cwd=root, check=True)
        graph = analyze_project(root)
        symbols = {item.id.qualified_name: item.id.value for item in graph.symbols}
        return root, symbols

    def _evidence(self, graph, symbols: dict[str, str]) -> dict[str, object]:
        return {
            "schema_version": 1,
            "analyzer_schema": 1,
            "registry_fingerprint": graph.registry_fingerprint,
            "environment_fingerprint": "test-environment",
            "learning_complete": True,
            "tests": {
                "tests/test_app.py::test_leaf[param-a]": {
                    "symbols": [symbols["leaf"], symbols["test_leaf"]],
                    "outcome": "passed",
                },
                "tests/test_app.py::test_other": {
                    "symbols": [symbols["other"], symbols["test_other"]],
                    "outcome": "passed",
                },
            },
        }

    def test_leaf_change_selects_only_evidence_mapped_parametrized_test(self):
        root, symbols = self._repository()
        (root / "app.py").write_text(
            "def leaf():\n    return 3\n\ndef other():\n    return 2\n", encoding="utf-8"
        )
        graph = analyze_project(root)
        evidence = self._evidence(graph, symbols)
        with patch("contractledger.impact.evidence_invalidation_reasons", return_value=()):
            plan = plan_impact(root, "HEAD", graph=graph, evidence=evidence)
        self.assertEqual(plan.selected_tests, ("tests/test_app.py::test_leaf[param-a]",))
        self.assertFalse(plan.full_run_required)
        self.assertEqual(plan.evidence_quality, "complete")
        self.assertEqual(json.loads(json.dumps(plan.to_dict()))["schema_version"], 1)

    def test_unrelated_function_change_selects_its_own_test(self):
        root, symbols = self._repository()
        (root / "app.py").write_text(
            "def leaf():\n    return 1\n\ndef other():\n    return 9\n", encoding="utf-8"
        )
        graph = analyze_project(root)
        evidence = self._evidence(graph, symbols)
        with patch("contractledger.impact.evidence_invalidation_reasons", return_value=()):
            plan = plan_impact(root, "HEAD", graph=graph, evidence=evidence)
        self.assertEqual(plan.selected_tests, ("tests/test_app.py::test_other",))
        self.assertFalse(plan.full_run_required)

    def test_deleted_function_keeps_old_dependents_and_falls_back_on_unknown_call(self):
        root, symbols = self._repository()
        (root / "app.py").write_text("def other():\n    return 2\n", encoding="utf-8")
        graph = analyze_project(root)
        evidence = self._evidence(graph, symbols)
        with patch("contractledger.impact.evidence_invalidation_reasons", return_value=()):
            plan = plan_impact(root, "HEAD", graph=graph, evidence=evidence)
        self.assertIn("tests/test_app.py::test_leaf[param-a]", plan.selected_tests)
        self.assertTrue(plan.full_run_required)
        self.assertTrue(plan.unresolved_edges)

    def test_changed_test_file_and_coverage_gap_force_full_suite(self):
        root, symbols = self._repository()
        (root / "app.py").write_text(
            "def leaf():\n    return 3\n\ndef other():\n    return 2\n", encoding="utf-8"
        )
        graph = analyze_project(root)
        evidence = self._evidence(graph, symbols)
        evidence["tests"] = {
            "tests/test_app.py::test_other": {
                "symbols": [symbols["other"], symbols["test_other"]],
                "outcome": "passed",
            }
        }
        with patch("contractledger.impact.evidence_invalidation_reasons", return_value=()):
            gap = plan_impact(root, "HEAD", graph=graph, evidence=evidence)
        self.assertTrue(gap.full_run_required)
        self.assertTrue(any("coverage gap" in reason for reason in gap.fallback_reasons))

        (root / "tests/test_app.py").write_text(
            (root / "tests/test_app.py").read_text(encoding="utf-8") + "\n# test edit\n",
            encoding="utf-8",
        )
        graph = analyze_project(root)
        with patch("contractledger.impact.evidence_invalidation_reasons", return_value=()):
            changed_test = plan_impact(root, "HEAD", graph=graph, evidence=evidence)
        self.assertTrue(changed_test.full_run_required)
        self.assertTrue(any("recollect" in reason for reason in changed_test.fallback_reasons))

    def test_missing_and_invalid_base_evidence_fall_back(self):
        root, _ = self._repository()
        (root / "app.py").write_text("def changed():\n    return 4\n", encoding="utf-8")
        plan = plan_impact(root, "missing-ref")
        self.assertTrue(plan.full_run_required)
        self.assertEqual(plan.evidence_quality, "missing")
        self.assertTrue(plan.fallback_reasons)


if __name__ == "__main__":
    unittest.main()
