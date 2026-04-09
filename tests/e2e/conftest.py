"""
Conftest for E2E tests — skips all tests unless --run-e2e is passed.
"""

import pytest


def pytest_addoption(parser):
    parser.addoption("--run-e2e", action="store_true", default=False, help="Run e2e tests")


def pytest_collection_modifyitems(config, items):
    if not config.getoption("--run-e2e"):
        skip = pytest.mark.skip(reason="Pass --run-e2e to run end-to-end tests")
        for item in items:
            if item.fspath and "e2e" in str(item.fspath):
                item.add_marker(skip)
