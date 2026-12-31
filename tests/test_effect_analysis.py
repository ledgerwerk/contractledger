from __future__ import annotations

import json
import unittest

from contractledger.analysis import analyze_sources
from contractledger.effect_analysis import analyze_effects


class EffectInferenceTests(unittest.TestCase):
    def test_transitive_effects_and_shortest_deterministic_witness(self):
        graph = analyze_sources(
            {
                "service.py": """from pathlib import Path
import requests

def fetch():
    \"\"\"Effects:
        network-read\"\"\"
    return requests.get('hidden')

def save(path: Path):
    \"\"\"Effects:
        filesystem-write\"\"\"
    path.write_bytes(b'data')

def sync(path: Path):
    \"\"\"Effects:
        network-read\"\"\"
    fetch()
    save(path)
"""
            }
        )
        report = analyze_effects(graph, policy="strict")
        sync = next(item for item in report.symbols if item.symbol.endswith(":sync#function:0"))
        self.assertEqual(sync.inferred, ("filesystem-write", "network-read"))
        violation = next(
            item
            for item in report.findings
            if item.symbol.endswith(":sync#function:0") and item.code == "CL-EFFECT-001"
        )
        self.assertIn("sync", violation.call_chain[0])
        self.assertIn("save", " -> ".join(violation.call_chain))
        self.assertEqual(violation.evidence_kind, "static")
        self.assertFalse(report.ok)

    def test_mutual_recursion_reaches_effect_fixed_point(self):
        graph = analyze_sources(
            {
                "module.py": (
                    "def first():\n"
                    "    second()\n"
                    "def second():\n"
                    "    first()\n"
                    "    open('data', 'w')\n"
                )
            }
        )
        report = analyze_effects(graph)
        first = next(item for item in report.symbols if item.symbol.endswith(":first#function:0"))
        second = next(item for item in report.symbols if item.symbol.endswith(":second#function:0"))
        self.assertEqual(first.inferred, ("filesystem-write",))
        self.assertEqual(second.inferred, ("filesystem-write",))
        self.assertIn("second", " -> ".join(first.witnesses[0].call_chain))

    def test_nested_body_is_not_attributed_but_definition_defaults_are(self):
        graph = analyze_sources(
            {
                "module.py": (
                    "def outer():\n"
                    "    def inner():\n"
                    "        open('nested')\n"
                    "    return None\n"
                    "def configured(path=open('config')):\n"
                    "    return path\n"
                )
            }
        )
        report = analyze_effects(graph)
        outer = next(item for item in report.symbols if item.symbol.endswith(":outer#function:0"))
        inner = next(
            item for item in report.symbols if item.symbol.endswith(":outer.inner#function:0")
        )
        module = next(item for item in report.symbols if item.symbol.endswith(":<module>#module:0"))
        self.assertEqual(outer.inferred, ())
        self.assertEqual(inner.inferred, ("filesystem-read",))
        self.assertEqual(module.inferred, ("filesystem-read",))

    def test_async_generator_and_property_effects_are_conservative(self):
        graph = analyze_sources(
            {
                "module.py": (
                    "class Reader:\n"
                    "    @property\n"
                    "    def data(self):\n"
                    "        return open('property').read()\n"
                    "async def async_read():\n"
                    "    open('async')\n"
                    "def generated():\n"
                    "    yield open('generator')\n"
                )
            }
        )
        report = analyze_effects(graph)
        for suffix in (
            ":Reader.data#function:0",
            ":async_read#async_function:0",
            ":generated#function:0",
        ):
            item = next(result for result in report.symbols if result.symbol.endswith(suffix))
            self.assertIn("filesystem-read", item.inferred)

    def test_inferred_effects_are_monotone_when_a_caller_is_added(self):
        base = analyze_effects(analyze_sources({"module.py": "def leaf():\n    open('data')\n"}))
        extended = analyze_effects(
            analyze_sources(
                {"module.py": "def leaf():\n    open('data')\ndef caller():\n    leaf()\n"}
            )
        )
        leaf_base = next(item for item in base.symbols if item.symbol.endswith(":leaf#function:0"))
        leaf_extended = next(
            item for item in extended.symbols if item.symbol.endswith(":leaf#function:0")
        )
        caller = next(
            item for item in extended.symbols if item.symbol.endswith(":caller#function:0")
        )
        self.assertTrue(set(leaf_base.inferred) <= set(leaf_extended.inferred))
        self.assertEqual(caller.inferred, leaf_extended.inferred)

    def test_unknown_call_propagates_and_is_not_pure(self):
        graph = analyze_sources({"module.py": "def dynamic(client):\n    client.send()\n"})
        report = analyze_effects(graph, policy="strict")
        symbol = report.symbols[1]
        self.assertEqual(symbol.inferred, ())
        self.assertTrue(symbol.unresolved)
        self.assertTrue(any(item.code == "CL-EFFECT-002" for item in report.findings))

    def test_typed_network_clients_preserve_effects_through_aliases(self):
        graph = analyze_sources(
            {
                "module.py": (
                    "from requests import Session\n"
                    "import httpx\n"
                    "def fetch(session: Session):\n"
                    "    session.get('hidden')\n"
                    "def post():\n"
                    "    client = httpx.AsyncClient()\n"
                    "    client.post('hidden')\n"
                )
            }
        )
        report = analyze_effects(graph)
        fetch = next(item for item in report.symbols if item.symbol.endswith(":fetch#function:0"))
        post = next(item for item in report.symbols if item.symbol.endswith(":post#function:0"))
        self.assertEqual(fetch.inferred, ("network-read",))
        self.assertEqual(post.inferred, ("network-write",))
        self.assertFalse(fetch.unresolved)
        self.assertFalse(post.unresolved)

    def test_declared_pure_conflicts_with_known_network_effect(self):
        graph = analyze_sources(
            {
                "module.py": (
                    "import requests\n"
                    "def fetch():\n"
                    "    '''Effects:\n"
                    "        pure'''\n"
                    "    requests.get('hidden')\n"
                )
            }
        )
        report = analyze_effects(graph, policy="strict")
        self.assertTrue(any(item.code == "CL-EFFECT-001" for item in report.findings))
        self.assertFalse(report.ok)

    def test_missing_declaration_is_distinct_from_explicit_pure(self):
        graph = analyze_sources(
            {
                "module.py": (
                    "def missing():\n"
                    "    return 1\n"
                    "def explicit():\n"
                    "    '''Effects:\n"
                    "        pure'''\n"
                    "    return 1\n"
                )
            }
        )
        report = analyze_effects(graph, policy="strict", require_declarations=True)
        missing = next(
            item for item in report.symbols if item.symbol.endswith(":missing#function:0")
        )
        explicit = next(
            item for item in report.symbols if item.symbol.endswith(":explicit#function:0")
        )
        self.assertEqual(missing.declared, ())
        self.assertEqual(explicit.declared, ("pure",))
        self.assertTrue(any(item.code == "CL-EFFECT-005" for item in report.findings))

    def test_protocol_implementation_must_respect_interface_upper_bound(self):
        graph = analyze_sources(
            {
                "ports.py": """from pathlib import Path
from typing import Protocol

class Port(Protocol):
    def read(self) -> bytes:
        \"\"\"Effects:
            filesystem-read\"\"\"
        ...

class Adapter(Port):
    def read(self) -> bytes:
        return Path('data').write_bytes(b'x')
"""
            }
        )
        report = analyze_effects(graph, policy="audit")
        finding = next(item for item in report.findings if item.evidence_kind == "protocol-bound")
        self.assertIn("filesystem-write", finding.inferred)
        self.assertEqual(finding.level, "warning")

    def test_deterministic_json_and_inventory_does_not_fail(self):
        graph = analyze_sources({"module.py": "def unknown():\n    external()\n"}, root="/repo")
        first = analyze_effects(graph).to_json()
        second = analyze_effects(graph).to_json()
        self.assertEqual(first, second)
        self.assertEqual(json.loads(first)["schema_version"], 1)
        self.assertTrue(analyze_effects(graph).ok)

    def test_unresolved_call_witness_is_site_local_and_redacts_arguments(self):
        graph = analyze_sources(
            {"module.py": "def call(client):\n    client.send('https://host.invalid/?secret=1')\n"}
        )
        report = analyze_effects(graph, policy="audit")
        finding = next(item for item in report.findings if item.code == "CL-EFFECT-002")
        self.assertEqual(finding.path, "module.py")
        self.assertEqual(finding.line, 2)
        self.assertNotIn("secret", report.to_json())


if __name__ == "__main__":
    unittest.main()
