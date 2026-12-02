"""Shared fixtures for the KeyHelp tests."""

from __future__ import annotations

import asyncio
from collections.abc import Generator
import sys

import pytest

from custom_components.keyhelp import api as keyhelp_api

pytest_plugins = ["pytest_homeassistant_custom_component"]


@pytest.hookimpl(trylast=True)
def pytest_configure(config: pytest.Config) -> None:
    """Keep sockets available on Windows.

    The plugin blocks sockets while allowing AF_UNIX socketpairs for asyncio. On
    Windows the ProactorEventLoop falls back to an AF_INET socketpair, which the
    block would reject. The tests only use aioresponses and never open a socket
    to the network.
    """
    if sys.platform == "win32":
        import pytest_socket

        pytest_socket.disable_socket = lambda *args, **kwargs: None
        # aiodns only works with the selector loop; older versions of the
        # test plugin did not switch the policy on their own.
        # The plugin installs its own policy and disables replacements, so
        # restore the setter before switching to the selector loop.
        selector_policy = getattr(asyncio, "WindowsSelectorEventLoopPolicy", None)
        if selector_policy is not None:
            asyncio.set_event_loop_policy = asyncio.events.set_event_loop_policy
            asyncio.set_event_loop_policy(selector_policy())

SERVER_PAYLOAD: dict = {
    "meta": {
        "hostname": "srv01",
        "panel_version": "25.1",
        "uptime": {"days": 1, "hours": 2, "minutes": 30, "seconds": 0},
    },
    "operating_system": {
        "updates": {
            "update_count": 3,
            "security_update_count": 1,
            "reboot_required": True,
        },
        "end_of_life": False,
    },
    "utilization": {
        "load": {"minute_1": 0.5, "minute_5": 0.4, "minute_15": 0.3, "percent": 5.0},
        "process_count": 120,
        "emails_in_queue": 0,
        "disk_space": {"used": 1000, "free": 9000, "percent": 10.0},
        "inodes": {"percent": 4.0},
        "memory": {"used": 512, "percent": 25.0},
        "swap": {"percent": 1.0},
    },
    "resources": {
        "admin_accounts": 1,
        "client_accounts": 1,
        "domains": 4,
        "subdomains": 2,
        "email_accounts": 3,
        "email_addresses": 5,
        "email_forwardings": 1,
        "databases": 2,
        "ftp_users": 1,
        "scheduled_tasks": 6,
        "consumed_disk_space": 1000,
        "traffic": 5000,
    },
    "components": {"php": "8.3", "kernel": "6.1", "mariadb": "10.11"},
}


@pytest.fixture(autouse=True)
def disable_retry_delays(monkeypatch: pytest.MonkeyPatch) -> None:
    """Do not wait between retries during tests."""
    monkeypatch.setattr(keyhelp_api, "RETRY_DELAYS", ())


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations: None) -> Generator[None]:
    """Load the custom integration in every test."""
    yield