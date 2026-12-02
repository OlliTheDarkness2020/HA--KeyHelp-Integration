"""Tests for the KeyHelp services."""

from __future__ import annotations

from aioresponses import aioresponses
import pytest

from homeassistant.auth.const import GROUP_ID_ADMIN, GROUP_ID_USER
from homeassistant.core import Context
from homeassistant.exceptions import ServiceValidationError, Unauthorized
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.keyhelp.const import (
    CONF_API_KEY,
    CONF_ENABLE_BACKUPS,
    CONF_ENABLE_CLIENTS,
    CONF_ENABLE_FAIL2BAN,
    CONF_HOST,
    CONF_VERIFY_SSL,
    DOMAIN,
)

from .conftest import SERVER_PAYLOAD

BASE = "https://keyhelp.example.com/api/v2"

ENTRY_DATA = {
    CONF_HOST: "keyhelp.example.com",
    CONF_API_KEY: "secret",
    CONF_VERIFY_SSL: True,
}
ENTRY_OPTIONS = {
    CONF_ENABLE_CLIENTS: False,
    CONF_ENABLE_BACKUPS: False,
    CONF_ENABLE_FAIL2BAN: True,
}
BANNED = [{"ip": "203.0.113.7", "jail": "sshd"}]


async def _async_setup_entry(hass, mock) -> MockConfigEntry:
    """Set up a config entry with mocked requests."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        data=ENTRY_DATA,
        options=ENTRY_OPTIONS,
        entry_id="test",
    )
    entry.add_to_hass(hass)
    mock.get(f"{BASE}/server", payload=SERVER_PAYLOAD, repeat=True)
    mock.get(f"{BASE}/fail2ban/banned-ips", payload=BANNED, repeat=True)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def test_services_are_registered(hass) -> None:
    """Test that all services are registered during setup."""
    with aioresponses() as mock:
        await _async_setup_entry(hass, mock)
    for service in (
        "reboot_server",
        "unban_ip",
        "create_login_url",
        "set_client_suspended",
    ):
        assert hass.services.has_service(DOMAIN, service)


async def test_services_register_without_config_entry(hass) -> None:
    """Test that the services exist even when no entry could be set up."""
    from custom_components.keyhelp import async_setup

    assert await async_setup(hass, {})
    for service in (
        "reboot_server",
        "unban_ip",
        "create_login_url",
        "set_client_suspended",
    ):
        assert hass.services.has_service(DOMAIN, service)


async def test_unban_ip(hass) -> None:
    """Test that an IP address is removed from the jails."""
    with aioresponses() as mock:
        entry = await _async_setup_entry(hass, mock)
        mock.delete(f"{BASE}/fail2ban/banned-ips/203.0.113.7", status=204)
        await hass.services.async_call(
            DOMAIN,
            "unban_ip",
            {"ip": "203.0.113.7", "config_entry": entry.entry_id},
            blocking=True,
        )
        await hass.async_block_till_done()
    assert entry.runtime_data.ops is not None
    assert entry.runtime_data.ops.data["banned_ips"] == BANNED


async def test_unban_unknown_ip(hass) -> None:
    """Test that unbanning an unknown address raises an error."""
    with aioresponses() as mock:
        entry = await _async_setup_entry(hass, mock)
        mock.delete(
            f"{BASE}/fail2ban/banned-ips/203.0.113.9",
            status=404,
            payload={"message": "unknown address"},
        )
        with pytest.raises(ServiceValidationError):
            await hass.services.async_call(
                DOMAIN,
                "unban_ip",
                {"ip": "203.0.113.9", "config_entry": entry.entry_id},
                blocking=True,
            )


async def test_create_login_url(hass) -> None:
    """Test that a login URL is returned to the caller."""
    with aioresponses() as mock:
        entry = await _async_setup_entry(hass, mock)
        mock.get(f"{BASE}/login/7", payload={"url": "https://panel.example.com/login/abc"})
        response = await hass.services.async_call(
            DOMAIN,
            "create_login_url",
            {"client": 7, "config_entry": entry.entry_id},
            blocking=True,
            return_response=True,
        )
    assert response == {"url": "https://panel.example.com/login/abc"}


async def test_reboot(hass) -> None:
    """Test that a reboot is requested."""
    with aioresponses() as mock:
        entry = await _async_setup_entry(hass, mock)
        mock.post(f"{BASE}/server/reboot", status=201, payload={"id": 1})
        await hass.services.async_call(
            DOMAIN,
            "reboot_server",
            {"config_entry": entry.entry_id},
            blocking=True,
        )


async def test_explicit_unloaded_entry_is_rejected(hass) -> None:
    """Test that an explicit but unloaded entry returns a validation error."""
    from custom_components.keyhelp import async_setup

    assert await async_setup(hass, {})
    entry = MockConfigEntry(
        domain=DOMAIN,
        data=ENTRY_DATA,
        entry_id="unloaded",
    )
    entry.add_to_hass(hass)

    with pytest.raises(ServiceValidationError, match="not loaded"):
        await hass.services.async_call(
            DOMAIN,
            "reboot_server",
            {"config_entry": entry.entry_id},
            blocking=True,
        )


async def test_services_require_admin(hass) -> None:
    """Test that a non admin user cannot call the services."""
    with aioresponses() as mock:
        entry = await _async_setup_entry(hass, mock)
    await hass.auth.async_create_user("owner", group_ids=[GROUP_ID_ADMIN])
    user = await hass.auth.async_create_user("limited", group_ids=[GROUP_ID_USER])
    assert not user.is_admin
    with pytest.raises(Unauthorized):
        await hass.services.async_call(
            DOMAIN,
            "reboot_server",
            {"config_entry": entry.entry_id},
            blocking=True,
            context=Context(user_id=user.id),
        )