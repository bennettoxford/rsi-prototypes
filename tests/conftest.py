"""Pytest configuration and fixtures for the test suite."""

import pytest
from playwright.sync_api import Page


@pytest.fixture(scope="session")
def base_url(request):
    """Base URL for the application. Override with --base-url option."""
    return request.config.getoption("--base-url", default="http://127.0.0.1:5000")


@pytest.fixture
def page(page: Page, base_url: str):
    """Page fixture with base_url injected."""
    # You can add any page-level configuration here
    page.set_default_timeout(30000)  # 30 second default timeout
    yield page
