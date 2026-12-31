from __future__ import annotations

import unittest
from types import SimpleNamespace

from contractledger.pytest_plugin import EvidencePlugin


class EvidencePluginTests(unittest.TestCase):
    def test_testmon_deselection_placeholders_without_nodeids_are_ignored(self):
        plugin = EvidencePlugin()

        plugin.pytest_deselected([SimpleNamespace(nodeid="tests/test_app.py::test_case"), object()])

        self.assertEqual(plugin.deselected, ["tests/test_app.py::test_case"])


if __name__ == "__main__":
    unittest.main()
