from __future__ import annotations

from collections.abc import Generator

import pytest

from .runtime import reset_current_test, set_current_test


class RuntimeContextPlugin:
    @pytest.hookimpl(hookwrapper=True)
    def pytest_runtest_protocol(self, item: pytest.Item) -> Generator[None]:
        token = set_current_test(item.nodeid)
        try:
            yield
        finally:
            reset_current_test(token)
