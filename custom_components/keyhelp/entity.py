"""Shared entity helpers for the KeyHelp integration."""

from __future__ import annotations

import asyncio
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import EntityPlatform
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import CONF_CLIENT_ENTITY_GENERATION, DOMAIN, MANUFACTURER
from .coordinator import KeyHelpBaseCoordinator
from .registry import generation_suffix, strip_generation

# Home Assistant 2026.11 deprecated ``via_device`` in favour of the device ID.
SUPPORTS_VIA_DEVICE_ID = "via_device_id" in getattr(DeviceInfo, "__annotations__", {})
# Home Assistant 2026.11 deprecated ``async_get_device(identifiers=...)``.
SUPPORTS_GET_DEVICE_BY_IDENTIFIER = hasattr(
    dr.DeviceRegistry, "async_get_device_by_identifier"
)


def _generation_suffix(entry: ConfigEntry) -> str:
    """Return the entity id suffix of the generation of the entry."""
    generation = entry.options.get(CONF_CLIENT_ENTITY_GENERATION, 0)
    return generation_suffix(generation if isinstance(generation, int) else 0)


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
        # Set when the entity is added to the platform, before the entity id of a
        # new entity is chosen. ``None`` means the entity is created for the
        # first time.
        self._known_entity_id: str | None = None
        super().__init__(coordinator, entry, server_coordinator)
        self._attr_device_info = self._build_client_device_info()

    def add_to_platform_start(
        self,
        hass: HomeAssistant,
        platform: EntityPlatform,
        parallel_updates: asyncio.Semaphore | None,
    ) -> None:
        """Remember the entity id the registry already knows."""
        registry = er.async_get(hass)
        unique_id = self._attr_unique_id
        if unique_id is not None:
            self._known_entity_id = registry.async_get_entity_id(
                platform.domain, platform.platform_name, unique_id
            )
        super().add_to_platform_start(hass, platform, parallel_updates)

    async def add_to_platform_finish(self) -> None:
        """Finish adding the entity and apply the generation suffix.

        Disabling the client monitoring removes the client devices together
        with their entities, so nothing is left in the registry that could
        restore the previous entity id. The suffix of the generation is applied
        once, when the entity is created, and stays for every later reload. An
        entity id that the registry already knows is kept unchanged, so a rename
        by the user survives the reloads.
        """
        self._async_apply_entity_id_suffix()
        await super().add_to_platform_finish()

    @callback
    def _async_apply_entity_id_suffix(self) -> None:
        """Give a newly created entity the suffix of the generation."""
        if self._known_entity_id is not None:
            # A known entity id is either renamed by the user or already carries
            # the suffix of the generation.
            return
        if self.hass is None or not self.entity_id:
            return
        suffix = _generation_suffix(self._entry)
        if not suffix:
            return
        domain, _, object_id = self.entity_id.partition(".")
        if not object_id:
            return
        base = strip_generation(object_id)
        if base + suffix == object_id:
            return
        registry = er.async_get(self.hass)
        new_entity_id = registry.async_get_available_entity_id(
            domain, f"{base}{suffix}"
        )
        registry.async_update_entity(self.entity_id, new_entity_id=new_entity_id)
        self.entity_id = new_entity_id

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
