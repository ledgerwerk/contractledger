from __future__ import annotations

import importlib.util
import io
import subprocess
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from contractledger.hypothesis_backend import HypothesisBackend
from contractledger.model import Clause, SymbolContract
from contractledger.runners import run_crosshair_target
from contractledger.verification import CrossHairBackend, condition_inventory, verify_symbols


class FakeProcess:
    def __init__(self, stdout: str = "", stderr: str = "", status: int = 0, timeout: bool = False):
        self.stdout = io.BytesIO(stdout.encode())
        self.stderr = io.BytesIO(stderr.encode())
        self.returncode: int | None = None
        self.pid = 10000000
        self.status = status
        self.timeout = timeout

    def wait(self, timeout: float | None = None) -> int:
        if self.timeout and self.returncode is None:
            raise subprocess.TimeoutExpired("crosshair", timeout)
        self.returncode = self.status
        return self.status

    def poll(self) -> int | None:
        return self.returncode


class FixedBackend:
    def __init__(self, name: str, status: str, valid_examples: int = 0):
        self.name = name
        self.status = status
        self.valid_examples = valid_examples

    def verify_target(
        self,
        target: str,
        root: Path,
        symbol: object,
        conditions: list[dict[str, object]],
        timeout: int,
        wall_timeout: float,
        min_valid_examples: int,
        strategy_modules: tuple[str, ...],
    ) -> dict[str, object]:
        del target, root, symbol, timeout, wall_timeout, min_valid_examples, strategy_modules
        for condition in conditions:
            condition["status"] = self.status
            condition["attempts"].append(
                {
                    "backend": self.name,
                    "status": self.status,
                    "valid_examples": self.valid_examples,
                    "diagnostic_code": self.status,
                }
            )
        return {"backend": self.name, "status": self.status, "conditions": conditions}


def _verify_hypothesis_target(
    root: Path,
    source_text: str,
    function_name: str,
    clauses: tuple[Clause, ...],
    *,
    min_valid_examples: int = 20,
    strategy_modules: tuple[str, ...] = (),
) -> tuple[dict[str, object], int]:
    root.mkdir(parents=True, exist_ok=True)
    source = root / "module.py"
    source.write_text(source_text, encoding="utf-8")
    function_line = next(
        index
        for index, line in enumerate(source_text.splitlines(), start=1)
        if line.startswith(f"def {function_name}(")
    )
    symbol = SimpleNamespace(
        symbol=f"module.py:{function_name}",
        path="module.py",
        qualname=function_name,
        kind="function",
        lineno=function_line,
        end_lineno=len(source_text.splitlines()),
        clauses=clauses,
        effects=(),
        purity_facts=None,
        signature=None,
    )
    return verify_symbols(
        root,
        [symbol],
        target_label="module.py",
        backend_names=("hypothesis",),
        selection="hypothesis",
        timeout=1,
        total_timeout=15,
        policy="tested",
        min_valid_examples=min_valid_examples,
        strategy_modules=strategy_modules,
        backends={"hypothesis": HypothesisBackend()},
    )


class VerificationRunnerTests(unittest.TestCase):
    def test_inventory_uses_stable_condition_ids_and_source_lines(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            source = Path(temporary_directory) / "module.py"
            source.write_text(
                "def f(value: int) -> int:\n"
                '    """Docs\n'
                "    pre: value >= 0\n"
                "    post: __return__ >= value\n"
                "    post: __return__ < 10\n"
                '    """\n'
                "    return value\n",
                encoding="utf-8",
            )
            symbol = SimpleNamespace(
                lineno=1,
                end_lineno=7,
                path="module.py",
                clauses=(
                    Clause("pre", "value >= 0", "pre: value >= 0"),
                    Clause("post", "__return__ >= value", "post: __return__ >= value"),
                    Clause("post", "__return__ < 10", "post: __return__ < 10"),
                ),
            )
            conditions = condition_inventory(source, symbol)

        self.assertEqual([item["id"] for item in conditions], ["pre:0", "post:0", "post:1"])
        self.assertEqual([item["source"]["line"] for item in conditions], [3, 4, 5])

    def test_inventory_uses_multiline_clause_headers_for_stable_source_lines(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            source = Path(temporary_directory) / "module.py"
            source.write_text(
                "def f(value: int) -> int:\n"
                '    """\n'
                "    post: (\n"
                "        __return__ >= value\n"
                "    )\n"
                '    """\n'
                "    return value\n",
                encoding="utf-8",
            )
            symbol = SimpleNamespace(
                lineno=1,
                end_lineno=7,
                path="module.py",
                clauses=(
                    Clause(
                        "post",
                        "(\n    __return__ >= value\n)",
                        "post: (\n    __return__ >= value\n)",
                    ),
                ),
            )
            conditions = condition_inventory(source, symbol)

        self.assertEqual(conditions[0]["id"], "post:0")
        self.assertEqual(conditions[0]["source"]["line"], 3)

    def test_structured_crosshair_reports_multiline_contract_as_unsupported(self):
        symbol = SimpleNamespace(
            clauses=(Clause("post", "(\n    True\n)", "post: (\n    True\n)"),)
        )
        condition = {"required": True, "status": "inconclusive", "attempts": []}
        with (
            patch("contractledger.verification.importlib.util.find_spec", return_value=object()),
            patch("contractledger.runners.run_crosshair_target") as run_crosshair_target,
        ):
            report = CrossHairBackend().verify_target(
                "module.py:1",
                Path("."),
                symbol,
                [condition],
                1,
                1.0,
                20,
                (),
            )

        self.assertEqual(report["status"], "unsupported")
        self.assertEqual(report["diagnostic_code"], "multiline_contract_unsupported")
        self.assertEqual(condition["status"], "unsupported")
        self.assertEqual(
            condition["attempts"][0]["diagnostic_code"], "multiline_contract_unsupported"
        )
        run_crosshair_target.assert_not_called()

    def test_multiline_class_invariant_marks_method_crosshair_unsupported(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            source_path = root / "module.py"
            source_path.write_text(
                "\n".join(
                    [
                        "class Example:",
                        '    """inv: (',
                        "        self.value >= 0",
                        '    )"""',
                        "    def to_dict(self):",
                        '        """post[]: __return__ == self.value"""',
                        "        return self.value",
                    ]
                )
                + "\n",
                encoding="utf-8",
            )
            symbol = SymbolContract(
                symbol="module.py:Example.to_dict",
                path="module.py",
                qualname="Example.to_dict",
                lineno=5,
                end_lineno=7,
                kind="function",
                is_public=True,
                parameters=("self",),
                annotated_parameters=(),
                return_annotated=False,
                clauses=(
                    Clause(
                        "post[]",
                        "__return__ == self.value",
                        "post[]: __return__ == self.value",
                    ),
                ),
            )
            condition = {"required": True, "status": "inconclusive", "attempts": []}
            with (
                patch(
                    "contractledger.verification.importlib.util.find_spec", return_value=object()
                ),
                patch("contractledger.runners.run_crosshair_target") as run_crosshair_target,
            ):
                report = CrossHairBackend().verify_target(
                    f"{source_path}:5",
                    root,
                    symbol,
                    [condition],
                    1,
                    1.0,
                    20,
                    (),
                )

        self.assertEqual(report["status"], "unsupported")
        self.assertEqual(report["diagnostic_code"], "multiline_contract_unsupported")
        self.assertEqual(condition["status"], "unsupported")
        run_crosshair_target.assert_not_called()

    def test_counterexample_is_attributed_to_condition_not_exit_code(self):
        condition = {
            "id": "post:0",
            "kind": "post",
            "source": {"path": "module.py", "line": 4},
            "status": "inconclusive",
            "attempts": [],
        }
        process = FakeProcess("/tmp/module.py:4: error: false for f(0)\n", status=1)
        with patch("contractledger.runners.subprocess.Popen", return_value=process) as popen:
            report = run_crosshair_target("/tmp/module.py:1", [condition], 1)

        self.assertEqual(report["status"], "counterexample")
        self.assertEqual(condition["status"], "counterexample")
        self.assertEqual(condition["attempts"][0]["diagnostic_code"], "counterexample")
        self.assertIn("--report_all", popen.call_args.args[0])

    def test_not_confirmed_crosshair_info_is_inconclusive(self):
        confirmed = {
            "id": "post:0",
            "kind": "post",
            "source": {"path": "module.py", "line": 4},
            "status": "inconclusive",
            "attempts": [],
        }
        not_confirmed = {
            "id": "post:1",
            "kind": "post",
            "source": {"path": "module.py", "line": 5},
            "status": "inconclusive",
            "attempts": [],
        }
        process = FakeProcess(
            "/tmp/module.py:4: info: Confirmed over all paths.\n"
            "/tmp/module.py:5: info: Not confirmed.\n"
        )
        with patch("contractledger.runners.subprocess.Popen", return_value=process):
            report = run_crosshair_target("/tmp/module.py:1", [confirmed, not_confirmed], 1)

        self.assertEqual(report["status"], "completed")
        self.assertEqual(confirmed["status"], "confirmed")
        self.assertEqual(not_confirmed["status"], "inconclusive")
        self.assertEqual(not_confirmed["attempts"][0]["diagnostic_code"], "crosshair_inconclusive")

    def test_exit_one_without_counterexample_is_engine_error(self):
        condition = {
            "id": "post:0",
            "kind": "post",
            "source": {"path": "module.py", "line": 4},
            "status": "inconclusive",
            "attempts": [],
        }
        process = FakeProcess("", "unclassified backend output", status=1)
        with patch("contractledger.runners.subprocess.Popen", return_value=process):
            report = run_crosshair_target("/tmp/module.py:1", [condition], 1)

        self.assertEqual(report["status"], "engine_error")
        self.assertEqual(condition["status"], "engine_error")
        self.assertEqual(
            condition["attempts"][0]["diagnostic_code"], "malformed_or_unclassified_exit"
        )

    def test_internal_error_preserves_completed_condition_and_marks_missing_condition(self):
        completed = {
            "id": "post:0",
            "kind": "post",
            "source": {"path": "module.py", "line": 4},
            "status": "inconclusive",
            "attempts": [],
        }
        missing = {
            "id": "post:1",
            "kind": "post",
            "source": {"path": "module.py", "line": 5},
            "status": "inconclusive",
            "attempts": [],
        }
        process = FakeProcess(
            "/tmp/module.py:4: info: Confirmed over all paths.\n",
            "crosshair.util.CrossHairInternal: failed\n",
            status=1,
        )
        with patch("contractledger.runners.subprocess.Popen", return_value=process):
            report = run_crosshair_target("/tmp/module.py:1", [completed, missing], 1)

        self.assertEqual(report["status"], "engine_error")
        self.assertEqual(completed["status"], "confirmed")
        self.assertEqual(missing["status"], "engine_error")
        self.assertEqual(missing["attempts"][0]["diagnostic_code"], "crosshair_internal")

    def test_timeout_marks_unfinished_conditions_and_retains_bounded_output(self):
        condition = {
            "id": "post:0",
            "kind": "post",
            "source": {"path": "module.py", "line": 4},
            "status": "inconclusive",
            "attempts": [],
        }
        process = FakeProcess("partial", timeout=True)
        with (
            patch("contractledger.runners.subprocess.Popen", return_value=process),
            patch(
                "contractledger.runners.stop_process",
                side_effect=lambda proc: setattr(proc, "returncode", -9),
            ),
        ):
            report = run_crosshair_target("/tmp/module.py:1", [condition], 1, output_limit=8)

        self.assertEqual(report["status"], "timeout")
        self.assertEqual(condition["status"], "timeout")
        self.assertLessEqual(len(report["stdout"].encode()) + len(report["stderr"].encode()), 8)

    def test_later_target_runs_after_prior_internal_error(self):
        first_condition = {
            "id": "post:0",
            "kind": "post",
            "source": {"path": "first.py", "line": 2},
            "status": "inconclusive",
            "attempts": [],
        }
        second_condition = {
            "id": "post:0",
            "kind": "post",
            "source": {"path": "second.py", "line": 2},
            "status": "inconclusive",
            "attempts": [],
        }
        processes = [
            FakeProcess("", "CrossHairInternal: failure\n", status=1),
            FakeProcess("/tmp/second.py:2: info: Confirmed over all paths.\n"),
        ]
        with patch("contractledger.runners.subprocess.Popen", side_effect=processes):
            first = run_crosshair_target("/tmp/first.py:1", [first_condition], 1)
            second = run_crosshair_target("/tmp/second.py:1", [second_condition], 1)

        self.assertEqual(first["status"], "engine_error")
        self.assertEqual(second["status"], "completed")
        self.assertEqual(second_condition["status"], "confirmed")

    @unittest.skipUnless(importlib.util.find_spec("crosshair") is not None, "CrossHair is optional")
    def test_real_crosshair_confirms_a_simple_postcondition(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            source = Path(temporary_directory) / "module.py"
            source.write_text(
                "def f(value: int) -> int:\n"
                '    """post: __return__ >= value"""\n'
                "    return value + 1\n",
                encoding="utf-8",
            )
            symbol = SimpleNamespace(
                lineno=1,
                end_lineno=3,
                path="module.py",
                clauses=(Clause("post", "__return__ >= value", "post: __return__ >= value"),),
            )
            conditions = condition_inventory(source, symbol)
            report = run_crosshair_target(f"{source}:1", conditions, 1)

        self.assertEqual(report["status"], "completed")
        self.assertEqual(conditions[0]["status"], "confirmed")

    def test_auto_fallback_preserves_engine_error_and_strict_policy_rejects_tested_only(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            (root / "module.py").write_text(
                'def f() -> bool:\n    """post: __return__"""\n    return True\n',
                encoding="utf-8",
            )
            symbol = SimpleNamespace(
                symbol="module.py:f",
                path="module.py",
                lineno=1,
                end_lineno=3,
                clauses=(Clause("post", "__return__", "post: __return__"),),
            )
            backends = {
                "crosshair": FixedBackend("crosshair", "engine_error"),
                "hypothesis": FixedBackend("hypothesis", "tested", valid_examples=200),
            }
            strict, strict_exit = verify_symbols(
                root,
                [symbol],
                target_label="module.py",
                backend_names=("crosshair", "hypothesis"),
                selection="auto",
                timeout=1,
                total_timeout=2,
                policy="strict-symbolic",
                backends=backends,
            )
            tested, tested_exit = verify_symbols(
                root,
                [symbol],
                target_label="module.py",
                backend_names=("crosshair", "hypothesis"),
                selection="auto",
                timeout=1,
                total_timeout=2,
                policy="tested",
                backends=backends,
            )

        self.assertEqual(strict_exit, 3)
        self.assertEqual(tested_exit, 0)
        self.assertEqual(tested["conditions"][0]["status"], "tested")
        self.assertEqual(
            [attempt["status"] for attempt in tested["conditions"][0]["attempts"]],
            ["engine_error", "tested"],
        )
        self.assertEqual(tested["coverage_gaps"][0]["status"], "engine_error")
        self.assertFalse(strict["ok"])

    def test_counterexample_survives_disagreeing_successful_backend(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            (root / "module.py").write_text(
                'def f() -> bool:\n    """post: __return__"""\n    return True\n',
                encoding="utf-8",
            )
            symbol = SimpleNamespace(
                symbol="module.py:f",
                path="module.py",
                lineno=1,
                end_lineno=3,
                clauses=(Clause("post", "__return__", "post: __return__"),),
            )
            report, status = verify_symbols(
                root,
                [symbol],
                target_label="module.py",
                backend_names=("crosshair", "hypothesis"),
                selection="all",
                timeout=1,
                total_timeout=2,
                policy="tested",
                backends={
                    "crosshair": FixedBackend("crosshair", "counterexample"),
                    "hypothesis": FixedBackend("hypothesis", "tested", valid_examples=200),
                },
            )

        self.assertEqual(status, 1)
        self.assertEqual(report["conditions"][0]["status"], "counterexample")
        self.assertTrue(report["conditions"][0]["disagreement"])


@unittest.skipUnless(importlib.util.find_spec("hypothesis") is not None, "Hypothesis is optional")
class HypothesisBackendTests(unittest.TestCase):
    @unittest.skipUnless(importlib.util.find_spec("crosshair") is not None, "CrossHair is optional")
    def test_multiline_contracts_keep_condition_identity_through_auto_and_all_backends(self):
        source_text = (
            "def f(value: int) -> int:\n"
            '    """\n'
            "    post: (\n"
            "        __return__ == value + 1\n"
            "    )\n"
            "    post: (\n"
            "        __return__ > value\n"
            "    )\n"
            "    Effects:\n"
            "        pure\n"
            '    """\n'
            "    return value + 1\n"
        )
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            (root / "module.py").write_text(source_text, encoding="utf-8")
            symbol = SimpleNamespace(
                symbol="module.py:f",
                path="module.py",
                qualname="f",
                kind="function",
                lineno=1,
                end_lineno=len(source_text.splitlines()),
                clauses=(
                    Clause(
                        "post",
                        "(\n    __return__ == value + 1\n)",
                        "post: (\n    __return__ == value + 1\n)",
                    ),
                    Clause(
                        "post",
                        "(\n    __return__ > value\n)",
                        "post: (\n    __return__ > value\n)",
                    ),
                ),
                effects=("pure",),
                purity_facts=None,
                signature=None,
            )
            for selection in ("auto", "all"):
                report, status = verify_symbols(
                    root,
                    [symbol],
                    target_label="module.py",
                    backend_names=("crosshair", "hypothesis"),
                    selection=selection,
                    timeout=1,
                    total_timeout=15,
                    policy="tested",
                    min_valid_examples=20,
                    backends={
                        "crosshair": CrossHairBackend(),
                        "hypothesis": HypothesisBackend(),
                    },
                )
                required = [
                    condition for condition in report["conditions"] if condition["required"]
                ]
                self.assertEqual(status, 0)
                self.assertEqual(report["status"], "passed")
                self.assertEqual([condition["id"] for condition in required], ["post:0", "post:1"])
                for condition in required:
                    self.assertEqual(condition["status"], "tested")
                    self.assertEqual(
                        [attempt["status"] for attempt in condition["attempts"]],
                        ["unsupported", "tested"],
                    )
                    self.assertEqual(
                        condition["attempts"][0]["diagnostic_code"],
                        "multiline_contract_unsupported",
                    )

    def test_pydantic_candidates_run_validators_and_count_rejections(self):
        source = '''from typing import Literal, Self
from pydantic import BaseModel, model_validator

class Settings(BaseModel):
    kind: Literal["one", "two"]
    count: int

    @model_validator(mode="after")
    def validate_settings(self) -> Self:
        if self.kind == "two":
            raise ValueError("unsupported")
        return self

def check_settings(settings: Settings) -> bool:
    """post: __return__"""
    return settings.kind == "one"
'''
        with tempfile.TemporaryDirectory() as temporary_directory:
            report, status = _verify_hypothesis_target(
                Path(temporary_directory),
                source,
                "check_settings",
                (Clause("post", "__return__", "post: __return__"),),
            )

        condition = report["conditions"][0]
        attempt = condition["attempts"][0]
        self.assertEqual(status, 0)
        self.assertEqual(condition["status"], "tested")
        self.assertGreaterEqual(attempt["valid_examples"], 20)
        self.assertGreater(attempt["rejected_candidates"], 0)

    def test_impossible_precondition_is_inconclusive_with_no_valid_examples(self):
        source = '''def f(value: int) -> int:
    """pre: value > 10000
    post: __return__ >= 0"""
    return value
'''
        with tempfile.TemporaryDirectory() as temporary_directory:
            report, status = _verify_hypothesis_target(
                Path(temporary_directory),
                source,
                "f",
                (
                    Clause("pre", "value > 10000", "pre: value > 10000"),
                    Clause("post", "__return__ >= 0", "post: __return__ >= 0"),
                ),
            )

        condition = next(item for item in report["conditions"] if item["kind"] == "post")
        self.assertEqual(status, 3)
        self.assertEqual(condition["status"], "inconclusive")
        self.assertEqual(condition["attempts"][0]["valid_examples"], 0)
        self.assertGreater(condition["attempts"][0]["precondition_rejections"], 0)

    def test_positional_only_and_keyword_only_parameters_are_supported(self):
        source = '''def f(value: int, /, *, offset: int = 1) -> int:
    """post: __return__ == value + offset"""
    return value + offset
'''
        with tempfile.TemporaryDirectory() as temporary_directory:
            report, status = _verify_hypothesis_target(
                Path(temporary_directory),
                source,
                "f",
                (
                    Clause(
                        "post",
                        "__return__ == value + offset",
                        "post: __return__ == value + offset",
                    ),
                ),
            )

        self.assertEqual(status, 0)
        self.assertEqual(report["conditions"][0]["status"], "tested")
        self.assertGreaterEqual(report["conditions"][0]["attempts"][0]["valid_examples"], 20)

    def test_mutating_target_is_classified_unsupported_before_execution(self):
        source = '''def f(values: list[int]) -> int:
    """post: __return__ >= 0"""
    values.append(1)
    return len(values)
'''
        with tempfile.TemporaryDirectory() as temporary_directory:
            report, status = _verify_hypothesis_target(
                Path(temporary_directory),
                source,
                "f",
                (Clause("post", "__return__ >= 0", "post: __return__ >= 0"),),
            )

        condition = report["conditions"][0]
        self.assertEqual(status, 3)
        self.assertEqual(condition["status"], "unsupported")
        self.assertEqual(condition["attempts"][0]["diagnostic_code"], "unsupported_target")

    def test_math_parameter_cannot_use_module_call_allowlist(self):
        source = '''def f(math: object) -> float:
    """post: __return__ >= 0"""
    return math.sin(0.0)
'''
        with tempfile.TemporaryDirectory() as temporary_directory:
            report, status = _verify_hypothesis_target(
                Path(temporary_directory),
                source,
                "f",
                (Clause("post", "__return__ >= 0", "post: __return__ >= 0"),),
            )

        condition = report["conditions"][0]
        self.assertEqual(status, 3)
        self.assertEqual(condition["status"], "unsupported")
        self.assertEqual(condition["attempts"][0]["diagnostic_code"], "unsupported_target")

    def test_evaluator_unpacking_is_explicitly_unsupported(self):
        source = """def f() -> dict[str, int]:
    return {"a": 1}
"""
        clauses = (
            Clause(
                "post",
                '__return__ == dict(**{"a": 1})',
                'post: __return__ == dict(**{"a": 1})',
            ),
            Clause(
                "post",
                '__return__ == {"a": 1, **{}}',
                'post: __return__ == {"a": 1, **{}}',
            ),
        )
        with tempfile.TemporaryDirectory() as temporary_directory:
            report, status = _verify_hypothesis_target(
                Path(temporary_directory), source, "f", clauses
            )

        self.assertEqual(status, 3)
        self.assertEqual(
            [condition["status"] for condition in report["conditions"]],
            ["unsupported", "unsupported"],
        )
        self.assertTrue(
            all(
                condition["attempts"][0]["diagnostic_code"] == "unsupported_contract_semantics"
                for condition in report["conditions"]
            )
        )

    def test_target_validation_error_is_a_counterexample_not_a_rejected_candidate(self):
        source = '''from pydantic import ValidationError

def f(value: int) -> bool:
    """post: __return__"""
    raise ValidationError.from_exception_data(
        "Model",
        [
            {
                "type": "value_error",
                "loc": ("value",),
                "input": value,
                "ctx": {"error": ValueError("bad")},
            }
        ],
    )
'''
        with tempfile.TemporaryDirectory() as temporary_directory:
            report, status = _verify_hypothesis_target(
                Path(temporary_directory),
                source,
                "f",
                (Clause("post", "__return__", "post: __return__"),),
            )

        condition = report["conditions"][0]
        attempt = condition["attempts"][0]
        self.assertEqual(status, 1)
        self.assertEqual(condition["status"], "counterexample")
        self.assertEqual(attempt["error_type"], "ValidationError")
        self.assertEqual(attempt["rejected_candidates"], 0)
        self.assertIsNotNone(attempt["reproduction"])

    def test_target_strategy_registration_and_mutable_old_state_classification(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            source = '''from dataclasses import dataclass

@dataclass(frozen=True)
class Token:
    amount: int

def f(token: Token) -> int:
    """post: __return__ >= 0"""
    return token.amount
'''
            strategies = """from hypothesis import strategies as st
from contractledger.hypothesis_backend import register_target_strategy
from module import Token

register_target_strategy("module.py:f", "token", st.builds(Token, st.integers(min_value=0)))
"""
            (root / "strategies.py").write_text(strategies, encoding="utf-8")
            registered, registered_status = _verify_hypothesis_target(
                root,
                source,
                "f",
                (Clause("post", "__return__ >= 0", "post: __return__ >= 0"),),
                strategy_modules=("strategies",),
            )
            old_state_source = '''def f(values: list[int]) -> int:
    """post[values]: __return__ >= len(values)"""
    return len(values)
'''
            old_state, old_state_status = _verify_hypothesis_target(
                root / "old",
                old_state_source,
                "f",
                (
                    Clause(
                        "post[values]",
                        "__return__ >= len(values)",
                        "post[values]: __return__ >= len(values)",
                    ),
                ),
            )

        self.assertEqual(registered_status, 0)
        self.assertEqual(registered["conditions"][0]["status"], "tested")
        self.assertEqual(old_state_status, 3)
        self.assertEqual(old_state["conditions"][0]["status"], "unsupported")
        self.assertEqual(
            old_state["conditions"][0]["attempts"][0]["diagnostic_code"],
            "unsupported_contract_semantics",
        )


if __name__ == "__main__":
    unittest.main()
