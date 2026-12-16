"""Binary sensor platform for the KeyHelp integration."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import KeyHelpConfigEntry
from .entity import KeyHelpClientEntity, KeyHelpEntity


@dataclass(frozen=True, kw_only=True)
class KeyHelpBinarySensorEntityDescription(BinarySensorEntityDescription):
    """Binary sensor description with a value extractor."""

    value_fn: Callable[[Any], bool | None] = lambda _data: None


def _get(data: Any, *keys: str) -> Any:
    """Return a nested value from the payload."""
    current = data
    for key in keys:
        if not isinstance(current, dict) or key not in current:
            return None
        current = current[key]
    return current


def _flag(*keys: str) -> Callable[[Any], bool | None]:
    """Return an extractor for a boolean value."""

    def _extract(data: Any) -> bool | None:
        value = _get(data, *keys)
        return value if isinstance(value, bool) else None

    return _extract


SERVER_BINARY_SENSORS: tuple[KeyHelpBinarySensorEntityDescription, ...] = (
    KeyHelpBinarySensorEntityDescription(
        key="reboot_required",
        translation_key="reboot_required",
        device_class=BinarySensorDeviceClass.PROBLEM,
        icon="mdi:restart-alert",
        value_fn=_flag("operating_system", "updates", "reboot_required"),
    ),
    KeyHelpBinarySensorEntityDescription(
        key="os_end_of_life",
        translation_key="os_end_of_life",
        device_class=BinarySensorDeviceClass.PROBLEM,
        icon="mdi:alert-octagon",
        value_fn=_flag("operating_system", "end_of_life"),
    ),
    KeyHelpBinarySensorEntityDescription(
        key="keyhelp_pro",
        translation_key="keyhelp_pro",
        icon="mdi:license",
        entity_registry_enabled_default=False,
        value_fn=_flag("meta", "keyhelp_pro"),
    ),
)


class KeyHelpServerBinarySensor(KeyHelpEntity, BinarySensorEntity):
    """Binary sensor of the KeyHelp server device."""

    entity_description: KeyHelpBinarySensorEntityDescription

    def __init__(
        self,
        coordinator: Any,
        entry: KeyHelpConfigEntry,
        description: KeyHelpBinarySensorEntityDescription,
    ) -> None:
        """Initialize the binary sensor."""
        super().__init__(coordinator, entry)
        self.entity_description = description
        self._attr_unique_id = f"{entry.entry_id}_{description.key}"

    @property
    def is_on(self) -> bool | None:
        """Return the state of the binary sensor."""
        return self.entity_description.value_fn(self.coordinator.data or {})


class KeyHelpReachableBinarySensor(KeyHelpEntity, BinarySensorEntity):
    """Binary sensor that reports the API availability."""

    _attr_translation_key = "api_reachable"
    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY

    def __init__(self, coordinator: Any, entry: KeyHelpConfigEntry) -> None:
        """Initialize the binary sensor."""
        super().__init__(coordinator, entry)
        self._attr_unique_id = f"{entry.entry_id}_api_reachable"

    @property
    def available(self) -> bool:
        """Keep the sensor available so it can report outages."""
        return True

    @property
    def is_on(self) -> bool:
        """Return whether the last update succeeded."""
        return self.coordinator.last_update_success


class KeyHelpClientSuspendedBinarySensor(KeyHelpClientEntity, BinarySensorEntity):
    """Binary sensor that reports whether a client is suspended."""

    _attr_translation_key = "suspended"
    _attr_icon = "mdi:account-cancel"

    def __init__(
        self,
        coordinator: Any,
        entry: KeyHelpConfigEntry,
        server_coordinator: Any,
        client_id: int,
    ) -> None:
        """Initialize the binary sensor."""
        super().__init__(coordinator, entry, server_coordinator, client_id)
        self._attr_unique_id = f"{entry.entry_id}_client_{client_id}_suspended"

    @property
    def is_on(self) -> bool | None:
        """Return whether the client account is suspended."""
        snapshot = self._snapshot()
        if snapshot is None:
            return None
        value = snapshot.client.get("is_suspended")
        return value if isinstance(value, bool) else None


async def async_setup_entry(
    hass: HomeAssistant,
    entry: KeyHelpConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the binary sensor platform."""
    runtime = entry.runtime_data
    async_add_entities(
        KeyHelpServerBinarySensor(runtime.server, entry, description)
        for description in SERVER_BINARY_SENSORS
    )
    async_add_entities([KeyHelpReachableBinarySensor(runtime.server, entry)])
    if runtime.clients is not None:
        _setup_client_entities(
            hass, entry, runtime.clients, runtime.server, async_add_entities
        )


@callback
def _setup_client_entities(
    hass: HomeAssistant,
    entry: KeyHelpConfigEntry,
    coordinator: Any,
    server_coordinator: Any,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Create binary sensors for all clients, including clients added later."""
    known: set[int] = set()

    def _add_client_entities(client_ids: set[int]) -> None:
        """Create the binary sensors for the given clients.

        A client that appears after the first setup is a new entity, so its
        entity id gets the suffix of the generation when it is created.
        """
        async_add_entities(
            [
                KeyHelpClientSuspendedBinarySensor(
                    coordinator, entry, server_coordinator, client_id
                )
                for client_id in client_ids
            ]
        )

    @callback
    def _add_new_clients() -> None:
        data = coordinator.data or {}
        new_clients = {client_id for client_id in data if client_id not in known}
        if not new_clients:
            return
        known.update(new_clients)
        _add_client_entities(new_clients)

    # The entities of the first setup are restored from the registry by their
    # unique id, so they do not get the suffix again. Only a client that
    # appears later is new.
    initial = set(coordinator.data or {})
    known.update(initial)
    _add_client_entities(initial)
    entry.async_on_unload(coordinator.async_add_listener(_add_new_clients))
    # Listeners that are added while a refresh is running are only called
    # after it, so catch up once to cover clients that appeared in between.
    _add_new_clients()