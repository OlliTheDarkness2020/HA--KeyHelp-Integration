"""Data update coordinators for the KeyHelp integration."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta
import logging
from typing import Any, NoReturn

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .api import KeyHelpAuthError, KeyHelpClient, KeyHelpError, KeyHelpNotFound
from .const import DEFAULT_OPS_INTERVAL, DOMAIN

_LOGGER = logging.getLogger(__name__)


def _raise_api_error(err: KeyHelpError) -> NoReturn:
    """Translate an API error into a config entry or update error."""
    if isinstance(err, KeyHelpAuthError):
        raise ConfigEntryAuthFailed(str(err)) from err
    raise UpdateFailed(str(err)) from err


class KeyHelpBaseCoordinator(DataUpdateCoordinator[Any]):
    """Base class for the KeyHelp coordinators."""

    def __init__(
        self,
        hass: HomeAssistant,
        entry: ConfigEntry,
        client: KeyHelpClient,
        *,
        name: str,
        update_interval: timedelta,
    ) -> None:
        """Initialize the coordinator."""
        super().__init__(
            hass,
            _LOGGER,
            name=f"{DOMAIN} {name}",
            update_interval=update_interval,
            config_entry=entry,
        )
        self.client = client
        self.entry = entry


class KeyHelpServerCoordinator(KeyHelpBaseCoordinator):
    """Poll the server information endpoint."""

    def __init__(
        self,
        hass: HomeAssistant,
        entry: ConfigEntry,
        client: KeyHelpClient,
        update_interval: timedelta,
    ) -> None:
        """Initialize the coordinator."""
        super().__init__(hass, entry, client, name="server", update_interval=update_interval)

    async def _async_update_data(self) -> dict[str, Any]:
        """Fetch the server information."""
        try:
            return await self.client.async_get_server()
        except KeyHelpError as err:
            _raise_api_error(err)


@dataclass
class KeyHelpClientData:
    """Data of a single client account."""

    client: dict[str, Any] = field(default_factory=dict)
    stats: dict[str, Any] = field(default_factory=dict)
    traffic: dict[str, Any] = field(default_factory=dict)


class KeyHelpClientsCoordinator(KeyHelpBaseCoordinator):
    """Poll all client accounts including their statistics."""

    def __init__(
        self,
        hass: HomeAssistant,
        entry: ConfigEntry,
        client: KeyHelpClient,
        update_interval: timedelta,
        traffic_interval: timedelta,
    ) -> None:
        """Initialize the coordinator."""
        super().__init__(hass, entry, client, name="clients", update_interval=update_interval)
        self._traffic_interval = traffic_interval
        self._traffic: dict[int, dict[str, Any]] = {}
        self._traffic_stamp: dict[int, datetime] = {}

    async def _async_update_data(self) -> dict[int, KeyHelpClientData]:
        """Fetch all client accounts and their statistics."""
        try:
            clients = await self.client.async_get_clients()
        except KeyHelpError as err:
            _raise_api_error(err)

        result: dict[int, KeyHelpClientData] = {}
        now = dt_util.utcnow()
        for client in clients:
            client_id = client.get("id")
            if not isinstance(client_id, int):
                continue
            snapshot = KeyHelpClientData(client=client)
            try:
                snapshot.stats = await self.client.async_get_client_stats(client_id)
            except KeyHelpNotFound:
                continue
            except KeyHelpAuthError as err:
                _raise_api_error(err)
            except KeyHelpError as err:
                _LOGGER.debug("Unable to fetch statistics for client %s: %s", client_id, err)

            last = self._traffic_stamp.get(client_id)
            if last is None or now - last >= self._traffic_interval:
                try:
                    self._traffic[client_id] = await self.client.async_get_client_traffic(client_id)
                    self._traffic_stamp[client_id] = now
                except KeyHelpError as err:
                    _LOGGER.debug("Unable to fetch traffic for client %s: %s", client_id, err)
            snapshot.traffic = self._traffic.get(client_id, {})
            result[client_id] = snapshot
        return result


class KeyHelpOpsCoordinator(KeyHelpBaseCoordinator):
    """Poll backup operations and fail2ban bans."""

    def __init__(
        self,
        hass: HomeAssistant,
        entry: ConfigEntry,
        client: KeyHelpClient,
        *,
        enable_backups: bool,
        enable_fail2ban: bool,
        update_interval: timedelta = timedelta(seconds=DEFAULT_OPS_INTERVAL),
    ) -> None:
        """Initialize the coordinator."""
        super().__init__(hass, entry, client, name="operations", update_interval=update_interval)
        self._enable_backups = enable_backups
        self._enable_fail2ban = enable_fail2ban

    async def _async_update_data(self) -> dict[str, Any]:
        """Fetch backup operations and banned IP addresses."""
        data: dict[str, Any] = {"backups": None, "banned_ips": None}
        requested = 0
        failed = 0

        if self._enable_backups:
            requested += 1
            try:
                data["backups"] = await self.client.async_get_backup_operations(sort="id", order="desc")
            except KeyHelpAuthError as err:
                _raise_api_error(err)
            except KeyHelpError as err:
                failed += 1
                _LOGGER.debug("Unable to fetch backup operations: %s", err)

        if self._enable_fail2ban:
            requested += 1
            try:
                data["banned_ips"] = await self.client.async_get_banned_ips()
            except KeyHelpAuthError as err:
                _raise_api_error(err)
            except KeyHelpError as err:
                failed += 1
                _LOGGER.debug("Unable to fetch banned IP addresses: %s", err)

        if requested and failed == requested:
            raise UpdateFailed("Unable to fetch KeyHelp operations data")
        return data