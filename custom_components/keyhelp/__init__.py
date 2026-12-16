"""The KeyHelp integration."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.typing import ConfigType

from .api import FIRST_REFRESH_TIMEOUT, REQUEST_TIMEOUT, KeyHelpClient
from .const import (
    CONF_API_KEY,
    CONF_CLIENT_ENTITY_GENERATION,
    CONF_CLIENT_PENDING_PURGE_IDS,
    CONF_CLIENTS_INTERVAL,
    CONF_ENABLE_BACKUPS,
    CONF_ENABLE_CLIENTS,
    CONF_ENABLE_FAIL2BAN,
    CONF_HOST,
    CONF_SCAN_INTERVAL,
    CONF_TRAFFIC_INTERVAL,
    CONF_VERIFY_SSL,
    CONFIG_ENTRY_VERSION,
    DEFAULT_CLIENTS_INTERVAL,
    DEFAULT_SCAN_INTERVAL,
    DEFAULT_TRAFFIC_INTERVAL,
    DEFAULT_VERIFY_SSL,
    DOMAIN,
)
from .coordinator import (
    KeyHelpClientsCoordinator,
    KeyHelpOpsCoordinator,
    KeyHelpServerCoordinator,
)
from .history import (
    async_delete_entity_history,
    async_dismiss_history_delete_failure,
    async_notify_history_delete_failed,
)
from .registry import (
    async_client_entity_ids,
    async_remove_client_devices,
)
from .services import async_setup_services

PLATFORMS: list[Platform] = [Platform.SENSOR, Platform.BINARY_SENSOR]

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

_LOGGER = logging.getLogger(__name__)


@dataclass
class KeyHelpRuntimeData:
    """Runtime data of a KeyHelp config entry."""

    client: KeyHelpClient
    server: KeyHelpServerCoordinator
    clients: KeyHelpClientsCoordinator | None
    ops: KeyHelpOpsCoordinator | None


type KeyHelpConfigEntry = ConfigEntry[KeyHelpRuntimeData]


def _int_option(entry: ConfigEntry, key: str, default: int) -> int:
    """Return an integer option with a fallback."""
    value = entry.options.get(key)
    return value if isinstance(value, int) else default


def _bool_option(entry: ConfigEntry, key: str, default: bool) -> bool:
    """Return a boolean option with a fallback."""
    value = entry.options.get(key)
    return value if isinstance(value, bool) else default


def _generation_option(entry: ConfigEntry) -> int:
    """Return the entity id generation of the entry."""
    generation = entry.options.get(CONF_CLIENT_ENTITY_GENERATION, 0)
    return generation if isinstance(generation, int) else 0


async def _async_set_client_entities(
    hass: HomeAssistant,
    entry: ConfigEntry,
    clients: KeyHelpClientsCoordinator,
) -> None:
    """Set up the client platforms.

    The client entities take the suffix of the entry generation when they are
    created, so the platforms are forwarded as they are.
    """
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)


async def async_migrate_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Migrate entries created before client monitoring became opt-in.

    Older entries without an explicit client option were set up with client
    monitoring enabled. Preserve that behaviour once instead of silently
    removing their entities; new entries start with the option disabled.
    """
    if entry.version > CONFIG_ENTRY_VERSION:
        return False
    if entry.version == 1:
        options = dict(entry.options)
        options.setdefault(CONF_ENABLE_CLIENTS, True)
        hass.config_entries.async_update_entry(
            entry,
            options=options,
            version=CONFIG_ENTRY_VERSION,
        )
    return True


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Register the services independently of a successful entry setup."""
    await async_setup_services(hass)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: KeyHelpConfigEntry) -> bool:
    """Set up KeyHelp from a config entry."""
    session = async_get_clientsession(hass)
    verify_ssl = entry.data.get(CONF_VERIFY_SSL, DEFAULT_VERIFY_SSL)
    client = KeyHelpClient(
        session,
        entry.data[CONF_HOST],
        entry.data[CONF_API_KEY],
        verify_ssl,
        request_timeout=FIRST_REFRESH_TIMEOUT,
    )
    client.retry = False
    if client.base_url.startswith("http://"):
        _LOGGER.warning(
            "KeyHelp %s is configured with plain HTTP, the API key is sent unencrypted",
            client.hostname,
        )
    if not verify_ssl:
        _LOGGER.warning(
            "SSL certificate verification is disabled for KeyHelp %s", client.hostname
        )

    server = KeyHelpServerCoordinator(
        hass,
        entry,
        client,
        timedelta(seconds=_int_option(entry, CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)),
    )
    await server.async_config_entry_first_refresh()

    clients: KeyHelpClientsCoordinator | None = None
    if _bool_option(entry, CONF_ENABLE_CLIENTS, False):
        clients = KeyHelpClientsCoordinator(
            hass,
            entry,
            client,
            timedelta(seconds=_int_option(entry, CONF_CLIENTS_INTERVAL, DEFAULT_CLIENTS_INTERVAL)),
            timedelta(seconds=_int_option(entry, CONF_TRAFFIC_INTERVAL, DEFAULT_TRAFFIC_INTERVAL)),
        )
        await clients.async_config_entry_first_refresh()

    enable_backups = _bool_option(entry, CONF_ENABLE_BACKUPS, True)
    enable_fail2ban = _bool_option(entry, CONF_ENABLE_FAIL2BAN, True)
    ops: KeyHelpOpsCoordinator | None = None
    if enable_backups or enable_fail2ban:
        ops = KeyHelpOpsCoordinator(
            hass,
            entry,
            client,
            enable_backups=enable_backups,
            enable_fail2ban=enable_fail2ban,
        )
        await ops.async_config_entry_first_refresh()

    client.retry = True
    client.request_timeout = REQUEST_TIMEOUT
    entry.runtime_data = KeyHelpRuntimeData(
        client=client,
        server=server,
        clients=clients,
        ops=ops,
    )

    if clients is None:
        # Only purge entities that still belong to this entry. The stored list
        # can be edited by an administrator, so it is not trusted on its own.
        allowed_ids = set(async_client_entity_ids(hass, entry))
        async_remove_client_devices(hass, entry)
        purge_ids = [
            item
            for item in entry.options.get(CONF_CLIENT_PENDING_PURGE_IDS) or []
            if isinstance(item, str) and item in allowed_ids
        ]
        if purge_ids:
            # The unload of the entities wrote their last states after the
            # deletion in the options flow, remove those as well.
            deleted = await async_delete_entity_history(hass, purge_ids)
            if deleted:
                async_dismiss_history_delete_failure(hass, entry.entry_id)
            else:
                async_notify_history_delete_failed(hass, entry.entry_id)

    if clients is not None:
        await _async_set_client_entities(hass, entry, clients)
    else:
        await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    entry.async_on_unload(entry.add_update_listener(_async_update_listener))
    await async_setup_services(hass)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: KeyHelpConfigEntry) -> bool:
    """Unload a KeyHelp config entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def _async_update_listener(
    hass: HomeAssistant,
    entry: KeyHelpConfigEntry,
    *_args: Any,
) -> None:
    """Reload the config entry after an options change."""
    await hass.config_entries.async_reload(entry.entry_id)