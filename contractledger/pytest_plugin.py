from __future__ import annotations

import json
import os
from collections.abc import Generator
from pathlib import Path
from typing import Any

import pytest


class EvidencePlugin:
    def __init__(self) -> None:
        self.collected: list[str] = []
        self.deselected: list[str] = []
        self.phases: dict[str, dict[str, str]] = {}

    def pytest_collection_finish(self, session: pytest.Session) -> None:
        self.collected = [item.nodeid for item in session.items]

    def pytest_deselected(self, items: list[Any]) -> None:
        for item in items:
            nodeid = getattr(item, "nodeid", None)
            if isinstance(nodeid, str):
                self.deselected.append(nodeid)

    @pytest.hookimpl(hookwrapper=True)
    def pytest_runtest_makereport(
        self, item: pytest.Item, call: pytest.CallInfo[Any]
    ) -> Generator[None, Any, None]:
        outcome: Any = yield
        report: Any = outcome.get_result()
        self.phases.setdefault(item.nodeid, {})[report.when] = report.outcome

    def pytest_sessionfinish(self, session: pytest.Session, exitstatus: int) -> None:
        destination_value = os.environ.get("CONTRACTLEDGER_EVIDENCE_RUN")
        if not destination_value:
            return
        payload = {
            "schema_version": 1,
            "collected": sorted(self.collected),
            "deselected": sorted(set(self.deselected)),
            "phases": {key: self.phases[key] for key in sorted(self.phases)},
            "exit_status": int(exitstatus),
            "complete": (
                int(exitstatus) == 0
                and not self.deselected
                and bool(self.collected)
                and set(self.collected) <= set(self.phases)
            ),
        }
        destination = Path(destination_value)
        destination.parent.mkdir(parents=True, exist_ok=True)
        temporary = destination.with_suffix(destination.suffix + ".tmp")
        temporary.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")
        temporary.replace(destination)


def pytest_configure(config: pytest.Config) -> None:
    config.pluginmanager.register(EvidencePlugin(), "contractledger-evidence")
