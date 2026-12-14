import tempfile
import unittest
from pathlib import Path

from contractledger.config import Config
from contractledger.contracts import discover
from contractledger.exports import ImportTarget, parse_module_exports

CONFIG = Config(
    include=(),
    exclude=(),
    require_public=False,
    crosshair_timeout=10,
    public_mode="exports",
    public_modules=("pkg.api",),
)


class ExportParserTests(unittest.TestCase):
    def test_literal_all_and_relative_import_aliases_are_parsed(self):
        module = parse_module_exports(
            "pkg/api.py",
            "from .services import create_task as create\n__all__ = ['create']\n",
        )

        self.assertEqual(module.module, "pkg.api")
        self.assertEqual(module.all_names, ("create",))
        self.assertTrue(module.has_all)
        self.assertFalse(module.dynamic_all)
        self.assertEqual(module.imports["create"], ImportTarget("pkg.services", "create_task"))
        self.assertIn("create", module.local_names)

    def test_package_relative_imports_and_module_aliases_are_parsed(self):
        module = parse_module_exports(
            "pkg/__init__.py",
            "from . import tasks as task_api\nimport pkg.services as services\n",
        )

        self.assertEqual(module.module, "pkg")
        self.assertEqual(module.imports["task_api"], ImportTarget("pkg", "tasks"))
        self.assertEqual(module.imports["services"], ImportTarget("pkg.services", None))

    def test_static_all_extension_and_dynamic_all_are_distinguished(self):
        static = parse_module_exports(
            "api.py",
            "__all__ = ['one']\n__all__ += ('two',)\n",
        )
        dynamic = parse_module_exports("api.py", "__all__ = make_names()\n")

        self.assertEqual(static.all_names, ("one", "two"))
        self.assertFalse(static.dynamic_all)
        self.assertTrue(dynamic.has_all)
        self.assertTrue(dynamic.dynamic_all)

    def test_dynamic_all_inside_control_flow_is_detected(self):
        module = parse_module_exports(
            "api.py",
            "if enabled:\n    __all__ = ['one']\n",
        )

        self.assertTrue(module.has_all)
        self.assertTrue(module.dynamic_all)

    def test_source_is_parsed_without_importing_it(self):
        module = parse_module_exports(
            "api.py",
            "import module_with_side_effects\n__all__ = ['module_with_side_effects']\n",
        )

        self.assertEqual(module.all_names, ("module_with_side_effects",))
        self.assertEqual(
            module.imports["module_with_side_effects"],
            ImportTarget("module_with_side_effects", None),
        )

    def test_discovery_resolves_multi_hop_reexports_and_retargeting_without_imports(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            package = root / "pkg"
            package.mkdir()
            (package / "api.py").write_text(
                "from .service import public_name as alias\n__all__ = ['alias']\n",
                encoding="utf-8",
            )
            (package / "service.py").write_text(
                "from .impl import function as public_name\n__all__ = ['public_name']\n",
                encoding="utf-8",
            )
            sentinel = root / "sentinel"
            (package / "impl.py").write_text(
                "from pathlib import Path\n"
                f"Path({str(sentinel)!r}).write_text('imported')\n"
                "def function() -> int: return 1\n"
                "def other() -> int: return 2\n",
                encoding="utf-8",
            )

            first = discover(root, root, CONFIG)
            (package / "service.py").write_text(
                "from .impl import other as public_name\n__all__ = ['public_name']\n",
                encoding="utf-8",
            )
            retargeted = discover(root, root, CONFIG)

        self.assertEqual(first.findings, ())
        self.assertEqual(first.exports[0].symbol, "pkg.api:alias")
        self.assertEqual(first.exports[0].definition, "pkg/impl.py:function")
        self.assertEqual(
            first.exports[0].resolution_chain,
            ("pkg.api:alias", "pkg.service:public_name", "pkg.impl:function"),
        )
        self.assertFalse(sentinel.exists())
        self.assertEqual(retargeted.exports[0].definition, "pkg/impl.py:other")

    def test_discovery_reports_cycles_and_unresolved_reexports(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            package = root / "pkg"
            package.mkdir()
            (package / "api.py").write_text(
                "from .service import public_name as alias\n__all__ = ['alias']\n",
                encoding="utf-8",
            )
            service = package / "service.py"
            service.write_text(
                "from .api import alias as public_name\n__all__ = ['public_name']\n",
                encoding="utf-8",
            )
            cyclic = discover(root, root, CONFIG)
            service.write_text(
                "from missing_module import public_name\n__all__ = ['public_name']\n",
                encoding="utf-8",
            )
            unresolved = discover(root, root, CONFIG)

        self.assertIn("export-cycle", {finding.code for finding in cyclic.findings})
        self.assertIn(
            "unresolved-public-export",
            {finding.code for finding in unresolved.findings},
        )

    def test_dynamic_public_surface_fails_closed(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            package = root / "pkg"
            package.mkdir()
            (package / "api.py").write_text("__all__ = make_names()\n", encoding="utf-8")

            result = discover(root, root, CONFIG)

        self.assertFalse(result.ok)
        self.assertIn("dynamic-public-surface", {finding.code for finding in result.findings})


if __name__ == "__main__":
    unittest.main()
