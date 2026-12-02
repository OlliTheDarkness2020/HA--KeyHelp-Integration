"""Tests for the KeyHelp coordinators."""

from __future__ import annotations

from datetime import timedelta

from aioresponses import aioresponses
import pytest

from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import UpdateFailed
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.keyhelp.api import KeyHelpClient
from custom_components.keyhelp.const import CONF_API_KEY, CONF_HOST, DOMAIN
from custom_components.keyhelp.coordinator import (
    KeyHelpClientsCoordinator,
    KeyHelpOpsCoordinator,
    KeyHelpServerCoordinator,
)

from .conftest import SERVER_PAYLOAD

BASE = "https://keyhelp.example.com/api/v2"
BACKUPS_URL = f"{BASE}/backups/operations?sort=id&order=desc"

CLIENTS = [{"id": 1, "username": "muster", "status": 1, "is_suspended": False}]
STATS = {
    "disk_space": {"value": 500, "max": 1000},
    "domains": {"value": 2, "max": 5},
}
TRAFFIC = {"http": {"in": 10, "out": 20, "requests": 7}}


def _client(hass) -> KeyHelpClient:
    """Create an API client for the tests."""
    return KeyHelpClient(async_get_clientsession(hass), "keyhelp.example.com", "secret")


def _entry() -> MockConfigEntry:
    """Create a config entry for the tests."""
    return MockConfigEntry(
        domain=DOMAIN,
        data={CONF_HOST: "keyhelp.example.com", CONF_API_KEY: "secret"},
    )


async def test_server_coordinator(hass) -> None:
    """Test that the server coordinator stores the payload."""
    coordinator = KeyHelpServerCoordinator(hass, _entry(), _client(hass), timedelta(seconds=60))
    with aioresponses() as mock:
        mock.get(f"{BASE}/server", payload=SERVER_PAYLOAD)
        await coordinator.async_refresh()
    assert coordinator.last_update_success
    assert coordinator.data["meta"]["hostname"] == "srv01"


async def test_server_coordinator_auth_error(hass) -> None:
    """Test that an invalid API key raises a reauth error."""
    coordinator = KeyHelpServerCoordinator(hass, _entry(), _client(hass), timedelta(seconds=60))
    with aioresponses() as mock:
        mock.get(f"{BASE}/server", status=401, payload={"message": "Invalid API key"})
        with pytest.raises(ConfigEntryAuthFailed):
            await coordinator._async_update_data()


async def test_server_coordinator_update_error(hass) -> None:
    """Test that other errors raise an update error."""
    coordinator = KeyHelpServerCoordinator(hass, _entry(), _client(hass), timedelta(seconds=60))
    with aioresponses() as mock:
        mock.get(f"{BASE}/server", status=400, payload={"message": "bad request"})
        with pytest.raises(UpdateFailed):
            await coordinator._async_update_data()


async def test_clients_coordinator(hass) -> None:
    """Test that clients, statistics and traffic are combined."""
    coordinator = KeyHelpClientsCoordinator(
        hass,
        _entry(),
        _client(hass),
        timedelta(seconds=300),
        timedelta(seconds=900),
    )
    with aioresponses() as mock:
        mock.get(f"{BASE}/clients", payload=CLIENTS)
        mock.get(f"{BASE}/clients/1/stats", payload=STATS)
        mock.get(f"{BASE}/clients/1/traffic", payload=TRAFFIC)
        await coordinator.async_refresh()
    assert coordinator.last_update_success
    snapshot = coordinator.data[1]
    assert snapshot.client["username"] == "muster"
    assert snapshot.stats["disk_space"]["max"] == 1000
    assert snapshot.traffic["http"]["requests"] == 7


async def test_clients_coordinator_traffic_is_cached(hass) -> None:
    """Test that traffic is only requested after its interval has passed."""
    coordinator = KeyHelpClientsCoordinator(
        hass,
        _entry(),
        _client(hass),
        timedelta(seconds=300),
        timedelta(seconds=900),
    )
    with aioresponses() as mock:
        mock.get(f"{BASE}/clients", payload=CLIENTS)
        mock.get(f"{BASE}/clients/1/stats", payload=STATS)
        mock.get(f"{BASE}/clients/1/traffic", payload=TRAFFIC)
        await coordinator.async_refresh()

    with aioresponses() as mock:
        mock.get(f"{BASE}/clients", payload=CLIENTS, repeat=True)
        mock.get(f"{BASE}/clients/1/stats", payload=STATS, repeat=True)
        await coordinator.async_refresh()
        assert len(mock.requests) == 2
    assert coordinator.data[1].traffic["http"]["requests"] == 7


async def test_clients_coordinator_skips_missing_stats(hass) -> None:
    """Test that clients without statistics are skipped."""
    coordinator = KeyHelpClientsCoordinator(
        hass,
        _entry(),
        _client(hass),
        timedelta(seconds=300),
        timedelta(seconds=900),
    )
    with aioresponses() as mock:
        mock.get(f"{BASE}/clients", payload=[{"id": 2, "username": "gone"}])
        mock.get(f"{BASE}/clients/2/stats", status=404, payload={"message": "not found"})
        await coordinator.async_refresh()
    assert coordinator.last_update_success
    assert coordinator.data == {}


async def test_ops_coordinator(hass) -> None:
    """Test backup operations and banned IP addresses."""
    coordinator = KeyHelpOpsCoordinator(
        hass,
        _entry(),
        _client(hass),
        enable_backups=True,
        enable_fail2ban=True,
    )
    with aioresponses() as mock:
        mock.get(
            BACKUPS_URL,
            payload=[{"id": 5, "state": "finished", "progress": 1.0}],
        )
        mock.get(f"{BASE}/fail2ban/banned-ips", payload=[{"ip": "203.0.113.7", "jail": "sshd"}])
        await coordinator.async_refresh()
    assert coordinator.data["backups"][0]["id"] == 5
    assert coordinator.data["banned_ips"][0]["ip"] == "203.0.113.7"


async def test_ops_coordinator_partial_failure(hass) -> None:
    """Test that a failing endpoint does not break the whole update."""
    coordinator = KeyHelpOpsCoordinator(
        hass,
        _entry(),
        _client(hass),
        enable_backups=True,
        enable_fail2ban=True,
    )
    with aioresponses() as mock:
        mock.get(BACKUPS_URL, status=500, payload={})
        mock.get(f"{BASE}/fail2ban/banned-ips", payload=[{"ip": "203.0.113.7", "jail": "sshd"}])
        await coordinator.async_refresh()
    assert coordinator.last_update_success
    assert coordinator.data["backups"] is None
    assert coordinator.data["banned_ips"][0]["ip"] == "203.0.113.7"


async def test_ops_coordinator_total_failure(hass) -> None:
    """Test that a complete failure raises an update error."""
    coordinator = KeyHelpOpsCoordinator(
        hass,
        _entry(),
        _client(hass),
        enable_backups=True,
        enable_fail2ban=True,
    )
    with aioresponses() as mock:
        mock.get(BACKUPS_URL, status=500, payload={})
        mock.get(f"{BASE}/fail2ban/banned-ips", status=500, payload={})
        with pytest.raises(UpdateFailed):
            await coordinator._async_update_data()