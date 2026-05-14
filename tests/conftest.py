"""Pytest configuration and fixtures for tg-gifts-sdk tests."""

from __future__ import annotations

import pytest


@pytest.fixture(scope="session")
def anyio_backend() -> str:
    """Use asyncio as the anyio backend."""
    return "asyncio"


# Configure pytest-asyncio
pytest_plugins = ["pytest_asyncio"]
