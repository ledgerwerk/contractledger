from __future__ import annotations

import subprocess
import tempfile
import unittest
from pathlib import Path

from contractledger.analysis import analyze_sources, detect_changes


def records(source: str):
    graph = analyze_sources({"sample.py": source})
    return graph, {item.id.qualified_name: item for item in graph.symbols}


class StaticAnalysisTests(unittest.TestCase):
    def test_import_alias_effect_and_shadowing(self):
        graph, symbols = records(
            """import requests as http

def fetch():
    return http.get('https://invalid.example')

def shadow(http):
    return http.get('not a request')
"""
        )
        self.assertIn("network-read", symbols["fetch"].direct_effects)
        self.assertIn("http.get", symbols["shadow"].unresolved)
        self.assertFalse(
            any(
                edge.target == "requests.get" and edge.caller == symbols["shadow"].id.value
                for edge in graph.edges
            )
        )

    def test_subprocess_call_variants_are_process_effects(self):
        _, symbols = records(
            """import subprocess

def call():
    subprocess.call(["git", "status"])

def check_call():
    subprocess.check_call(["git", "status"])

def run():
    subprocess.run(["git", "status"])

def check_output():
    subprocess.check_output(["git", "status"])

def popen():
    subprocess.Popen(["git", "status"])
"""
        )

        for name in ("call", "check_call", "run", "check_output", "popen"):
            with self.subTest(name=name):
                self.assertEqual(symbols[name].direct_effects, ("process-execution",))

    def test_open_modes_and_path_receivers(self):
        _, symbols = records(
            """from pathlib import Path
from shutil import copyfile

def read_default():
    open('data')

def write():
    open('data', 'w')

def update():
    open('data', 'r+')

def append():
    open('data', 'a')

def exclusive():
    open('data', 'x')


def uncertain(mode):
    open('data', mode)

def path_read(path: Path):
    path.read_text()

def path_write():
    Path('data').write_text('value')

def copy_file(source, destination):
    copyfile(source, destination)
"""
        )
        self.assertEqual(symbols["read_default"].direct_effects, ("filesystem-read",))
        self.assertEqual(symbols["write"].direct_effects, ("filesystem-write",))
        self.assertEqual(
            symbols["update"].direct_effects,
            ("filesystem-read", "filesystem-write"),
        )
        self.assertEqual(symbols["append"].direct_effects, ("filesystem-write",))
        self.assertEqual(symbols["exclusive"].direct_effects, ("filesystem-write",))
        self.assertEqual(
            symbols["copy_file"].direct_effects,
            ("filesystem-read", "filesystem-write"),
        )
        self.assertTrue(symbols["uncertain"].unresolved)
        self.assertEqual(symbols["path_read"].direct_effects, ("filesystem-read",))
        self.assertEqual(symbols["path_write"].direct_effects, ("filesystem-write",))

    def test_local_and_cross_module_call_edges_are_transitive_for_impact(self):
        graph = analyze_sources(
            {
                "pkg/__init__.py": "",
                "pkg/leaf.py": "def leaf():\n    return open('data')\n",
                "app.py": (
                    "from pkg.leaf import leaf\n"
                    "def middle():\n    leaf()\n"
                    "def root():\n    middle()\n"
                ),
            }
        )
        ids = {item.id.qualified_name: item.id.value for item in graph.symbols}
        self.assertIn(ids["middle"], graph.reverse_closure((ids["leaf"],)))
        self.assertIn(ids["root"], graph.reverse_closure((ids["leaf"],)))
        self.assertIn("<module>", {item.id.qualified_name for item in graph.symbols})

    def test_recursion_and_nested_function_body_scopes(self):
        graph, symbols = records(
            """def outer(flag):
    def nested():
        open('not executed yet')
    if flag:
        return outer(False)
    return None

def first():
    second()

def second():
    first()
"""
        )
        self.assertEqual(symbols["outer"].direct_effects, ())
        self.assertEqual(symbols["outer.nested"].direct_effects, ("filesystem-read",))
        self.assertTrue(any(edge.caller == symbols["first"].id.value for edge in graph.edges))
        self.assertTrue(any(edge.caller == symbols["second"].id.value for edge in graph.edges))

    def test_definition_time_defaults_and_decorators_belong_to_parent_scope(self):
        _, symbols = records(
            """def configure(path=open('config')):
    def nested():
        return open('later')
    return nested
"""
        )
        self.assertEqual(symbols["<module>"].direct_effects, ("filesystem-read",))
        self.assertEqual(symbols["configure"].direct_effects, ())
        self.assertEqual(symbols["configure.nested"].direct_effects, ("filesystem-read",))

    def test_imports_and_module_rebinding_are_not_executed_or_misclassified(self):
        _, symbols = records(
            "import requests\nrequests = object()\ndef call():\n    requests.get('hidden')\n"
        )
        self.assertNotIn("network-read", symbols["call"].direct_effects)
        self.assertTrue(symbols["call"].unresolved)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            marker = root / "marker.txt"
            source = root / "danger.py"
            source.write_text(
                f"from pathlib import Path\nPath({str(marker)!r}).write_text('bad')\n"
                "raise RuntimeError('imported')\n",
                encoding="utf-8",
            )
            graph = analyze_sources({"danger.py": source.read_text(encoding="utf-8")}, root=root)
        self.assertFalse(marker.exists())
        self.assertEqual(graph.diagnostics, ())

    def test_module_and_class_fingerprints_ignore_function_bodies(self):
        _, before = records(
            "class Reader:\n    def read(self):\n        return 1\ndef run():\n    return 1\n"
        )
        _, after = records(
            "class Reader:\n    def read(self):\n        return 2\ndef run():\n    return 2\n"
        )
        self.assertEqual(
            before["<module>"].implementation_hash, after["<module>"].implementation_hash
        )
        self.assertEqual(before["Reader"].implementation_hash, after["Reader"].implementation_hash)
        self.assertNotEqual(
            before["Reader.read"].implementation_hash, after["Reader.read"].implementation_hash
        )
        self.assertNotEqual(before["run"].implementation_hash, after["run"].implementation_hash)

    def test_fingerprints_exclude_locations_but_include_docstrings(self):
        _, first = records('def value(x=1):\n    """first"""\n    return x\n')
        _, shifted = records('\n\n\ndef value(x=1):\n    """first"""\n    return x\n')
        _, changed = records('def value(x=1):\n    """second"""\n    return x\n')
        self.assertEqual(first["value"].id, shifted["value"].id)
        self.assertEqual(first["value"].implementation_hash, shifted["value"].implementation_hash)
        self.assertNotEqual(first["value"].contract_hash, changed["value"].contract_hash)

    def test_parse_failure_is_diagnostic_and_does_not_create_empty_clean_graph(self):
        graph = analyze_sources({"broken.py": "def broken(:\n"})
        self.assertEqual(graph.symbols, ())
        self.assertEqual(graph.diagnostics[0].code, "parse-error")


class GitChangeTests(unittest.TestCase):
    def _git(self, root: Path, *args: str) -> None:
        subprocess.run(["git", *args], cwd=root, check=True, capture_output=True)

    def test_detects_renames_deletions_new_files_and_reverse_callers(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self._git(root, "init", "-q")
            self._git(root, "config", "user.email", "test@example.invalid")
            self._git(root, "config", "user.name", "Test")
            (root / "pkg").mkdir()
            (root / "pkg/__init__.py").write_text("", encoding="utf-8")
            (root / "pkg/leaf.py").write_text(
                "def leaf():\n    return 1\n\ndef gone():\n    return 2\n",
                encoding="utf-8",
            )
            (root / "app.py").write_text(
                "from pkg.leaf import leaf\n\ndef caller():\n    return leaf()\n",
                encoding="utf-8",
            )
            (root / "old.py").write_text("def renamed():\n    return 1\n", encoding="utf-8")
            self._git(root, "add", ".")
            self._git(root, "commit", "-qm", "base")

            (root / "pkg/leaf.py").write_text("def leaf():\n    return 3\n", encoding="utf-8")
            (root / "old.py").rename(root / "new.py")
            (root / "with space.py").write_text("def fresh():\n    return 1\n", encoding="utf-8")
            result = detect_changes(root, "HEAD")

        self.assertIn("pkg/leaf.py", result.changed_paths)
        self.assertIn("old.py", result.changed_paths)
        self.assertIn("new.py", result.changed_paths)
        self.assertIn("with space.py", result.changed_paths)
        self.assertTrue(any(item.endswith("gone#function:0") for item in result.removed_symbols))
        self.assertTrue(any(item.endswith("caller#function:0") for item in result.impacted_symbols))
        self.assertTrue(any(item.endswith("fresh#function:0") for item in result.changed_symbols))

    def test_non_python_resources_force_full_fallback(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self._git(root, "init", "-q")
            self._git(root, "config", "user.email", "test@example.invalid")
            self._git(root, "config", "user.name", "Test")
            (root / "app.py").write_text("def app():\n    return 1\n", encoding="utf-8")
            self._git(root, "add", ".")
            self._git(root, "commit", "-qm", "base")
            (root / "settings.json").write_text("{}", encoding="utf-8")
            result = detect_changes(root, "HEAD")
        self.assertTrue(result.full_run_required)
        self.assertTrue(result.fallback_reasons)


if __name__ == "__main__":
    unittest.main()
