"""Services of the KeyHelp integration."""

from __future__ import annotations

import logging
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant, ServiceCall, SupportsResponse
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers.service import async_register_admin_service

from .api import KeyHelpClient, KeyHelpError, KeyHelpNotFound
from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)

ATTR_CONFIG_ENTRY = "config_entry"
ATTR_IP = "ip"
ATTR_CLIENT = "client"
ATTR_SUSPENDED = "suspended"

SERVICE_REBOOT = "reboot_server"
SERVICE_UNBAN_IP = "unban_ip"
SERVICE_CREATE_LOGIN_URL = "create_login_url"
SERVICE_SET_SUSPENDED = "set_client_suspended"

REBOOT_SCHEMA = vol.Schema({vol.Optional(ATTR_CONFIG_ENTRY): str})

UNBAN_SCHEMA = vol.Schema(
    {
        vol.Optional(ATTR_CONFIG_ENTRY): str,
        vol.Required(ATTR_IP): str,
    }
)

LOGIN_URL_SCHEMA = vol.Schema(
    {
        vol.Optional(ATTR_CONFIG_ENTRY): str,
        vol.Required(ATTR_CLIENT): vol.Any(int, str),
    }
)

SUSPEND_SCHEMA = vol.Schema(
    {
        vol.Optional(ATTR_CONFIG_ENTRY): str,
        vol.Required(ATTR_CLIENT): vol.Any(int, str),
        vol.Required(ATTR_SUSPENDED): bool,
    }
)


def _resolve_entry(hass: HomeAssistant, call: ServiceCall) -> Any:
    """Return the config entry the service call belongs to."""
    entry_id = call.data.get(ATTR_CONFIG_ENTRY)
    if entry_id:
        entry = hass.config_entries.async_get_entry(entry_id)
        if entry is None or entry.domain != DOMAIN:
            raise ServiceValidationError(f"Unknown KeyHelp config entry: {entry_id}")
        if entry.state is not ConfigEntryState.LOADED:
            raise ServiceValidationError(
                f"KeyHelp config entry is not loaded: {entry_id}"
            )
        return entry

    entries = [
        entry
        for entry in hass.config_entries.async_entries(DOMAIN)
        if entry.state is ConfigEntryState.LOADED
    ]
    if not entries:
        raise HomeAssistantError("No KeyHelp config entry is loaded")
    if len(entries) > 1:
        raise ServiceValidationError(
            "Multiple KeyHelp config entries are configured, please specify config_entry"
        )
    return entries[0]


async def _async_client_id(client: KeyHelpClient, value: Any) -> int:
    """Resolve a client ID from an ID or a username."""
    if isinstance(value, bool):
        raise ServiceValidationError("Invalid client identifier")
    if isinstance(value, int):
        return value
    text = str(value).strip()
    if text.isdigit():
        return int(text)
    return await client.async_find_client_id(text)


async def _async_refresh(runtime: Any) -> None:
    """Refresh the coordinators after a mutation."""
    await runtime.server.async_request_refresh()
    if runtime.clients is not None:
        await runtime.clients.async_request_refresh()
    if runtime.ops is not None:
        await runtime.ops.async_request_refresh()


async def async_setup_services(hass: HomeAssistant) -> None:
    """Register the KeyHelp services."""
    if hass.services.has_service(DOMAIN, SERVICE_REBOOT):
        return

    async def _async_reboot(call: ServiceCall) -> None:
        """Reboot the KeyHelp server."""
        runtime = _resolve_entry(hass, call).runtime_data
        try:
            await runtime.client.async_reboot()
        except KeyHelpError as err:
            raise HomeAssistantError(f"Rebooting the server failed: {err}") from err
        _LOGGER.warning("Server reboot triggered through the KeyHelp service")

    async def _async_unban_ip(call: ServiceCall) -> None:
        """Unban an IP address."""
        runtime = _resolve_entry(hass, call).runtime_data
        ip_address = call.data[ATTR_IP]
        try:
            await runtime.client.async_unban_ip(ip_address)
        except KeyHelpNotFound as err:
            raise ServiceValidationError(f"IP address {ip_address} is not banned") from err
        except KeyHelpError as err:
            raise HomeAssistantError(f"Unbanning {ip_address} failed: {err}") from err
        await _async_refresh(runtime)

    async def _async_create_login_url(call: ServiceCall) -> dict[str, Any]:
        """Return a login URL for a client account."""
        runtime = _resolve_entry(hass, call).runtime_data
        try:
            client_id = await _async_client_id(runtime.client, call.data[ATTR_CLIENT])
            url = await runtime.client.async_create_login_url(client_id)
        except KeyHelpNotFound as err:
            raise ServiceValidationError("The client account does not exist") from err
        except KeyHelpError as err:
            raise HomeAssistantError(f"Creating a login URL failed: {err}") from err
        return {"url": url}

    async def _async_set_suspended(call: ServiceCall) -> None:
        """Suspend or unsuspend a client account."""
        runtime = _resolve_entry(hass, call).runtime_data
        try:
            client_id = await _async_client_id(runtime.client, call.data[ATTR_CLIENT])
            await runtime.client.async_update_client(
                client_id,
                {"is_suspended": call.data[ATTR_SUSPENDED]},
            )
        except KeyHelpNotFound as err:
            raise ServiceValidationError("The client account does not exist") from err
        except KeyHelpError as err:
            raise HomeAssistantError(f"Updating the client account failed: {err}") from err
        await _async_refresh(runtime)

    async_register_admin_service(
        hass, DOMAIN, SERVICE_REBOOT, _async_reboot, schema=REBOOT_SCHEMA
    )
    async_register_admin_service(
        hass, DOMAIN, SERVICE_UNBAN_IP, _async_unban_ip, schema=UNBAN_SCHEMA
    )
    async_register_admin_service(
        hass,
        DOMAIN,
        SERVICE_CREATE_LOGIN_URL,
        _async_create_login_url,
        schema=LOGIN_URL_SCHEMA,
        supports_response=SupportsResponse.ONLY,
    )
    async_register_admin_service(
        hass, DOMAIN, SERVICE_SET_SUSPENDED, _async_set_suspended, schema=SUSPEND_SCHEMA
    )