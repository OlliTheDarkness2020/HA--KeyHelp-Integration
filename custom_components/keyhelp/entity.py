"""Shared entity helpers for the KeyHelp integration."""

from __future__ import annotations

from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, MANUFACTURER
from .coordinator import KeyHelpBaseCoordinator

# Home Assistant 2026.11 deprecated ``via_device`` in favour of the device ID.
SUPPORTS_VIA_DEVICE_ID = "via_device_id" in getattr(DeviceInfo, "__annotations__", {})
# Home Assistant 2026.11 deprecated ``async_get_device(identifiers=...)``.
SUPPORTS_GET_DEVICE_BY_IDENTIFIER = hasattr(
    dr.DeviceRegistry, "async_get_device_by_identifier"
)


class KeyHelpEntity(CoordinatorEntity[KeyHelpBaseCoordinator]):
    """Base entity that belongs to the KeyHelp server device."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: KeyHelpBaseCoordinator,
        entry: ConfigEntry,
        server_coordinator: KeyHelpBaseCoordinator | None = None,
    ) -> None:
        """Initialize the entity."""
        super().__init__(coordinator)
        self._entry = entry
        self._server_coordinator = server_coordinator or coordinator
        self._attr_device_info = self._build_device_info()

    def _server_meta(self) -> dict[str, Any]:
        """Return the meta section of the server data."""
        data = self._server_coordinator.data or {}
        meta = data.get("meta") if isinstance(data, dict) else None
        return meta if isinstance(meta, dict) else {}

    def _build_device_info(self) -> DeviceInfo:
        """Return the device information of the server."""
        meta = self._server_meta()
        hostname = meta.get("hostname") or self._server_coordinator.client.hostname
        return DeviceInfo(
            identifiers={(DOMAIN, self._entry.entry_id)},
            manufacturer=MANUFACTURER,
            name=f"KeyHelp {hostname}",
            model="KeyHelp Server",
            sw_version=meta.get("panel_version"),
            configuration_url=self._server_coordinator.client.panel_url,
        )


class KeyHelpClientEntity(KeyHelpEntity):
    """Base entity that belongs to a KeyHelp client device."""

    def __init__(
        self,
        coordinator: KeyHelpBaseCoordinator,
        entry: ConfigEntry,
        server_coordinator: KeyHelpBaseCoordinator,
        client_id: int,
    ) -> None:
        """Initialize the entity."""
        self._client_id = client_id
        super().__init__(coordinator, entry, server_coordinator)
        self._attr_device_info = self._build_client_device_info()

    def _snapshot(self) -> Any:
        """Return the data snapshot of this client."""
        return (self.coordinator.data or {}).get(self._client_id)

    def _build_client_device_info(self) -> DeviceInfo:
        """Return the device information of the client."""
        snapshot = self._snapshot()
        client = snapshot.client if snapshot is not None else {}
        username = client.get("username") or f"Client {self._client_id}"
        return DeviceInfo(
            identifiers={(DOMAIN, f"{self._entry.entry_id}_client_{self._client_id}")},
            manufacturer=MANUFACTURER,
            name=str(username),
            model="KeyHelp Client",
            configuration_url=self._server_coordinator.client.panel_url,
        )

    @property
    def device_info(self) -> DeviceInfo:
        """Return the device information of the client and its parent device."""
        info = dict(self._attr_device_info or {})
        parent_id = self._async_parent_device_id()
        if parent_id is not None:
            info["via_device_id"] = parent_id
        else:
            info["via_device"] = (DOMAIN, self._entry.entry_id)
        return info  # type: ignore[return-value]

    def _async_parent_device_id(self) -> str | None:
        """Return the device ID of the KeyHelp server device if it is known."""
        if not SUPPORTS_VIA_DEVICE_ID or self.hass is None:
            return None
        registry = dr.async_get(self.hass)
        if SUPPORTS_GET_DEVICE_BY_IDENTIFIER:
            parent = registry.async_get_device_by_identifier(
                (DOMAIN, self._entry.entry_id),
                self._entry.entry_id,
            )
        else:
            parent = registry.async_get_device(
                identifiers={(DOMAIN, self._entry.entry_id)}
            )
        return parent.id if parent is not None else None