"""Registry helpers for the KeyHelp integration."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import device_registry as dr, entity_registry as er

from .const import DOMAIN


def _client_identifier_prefix(entry: ConfigEntry) -> str:
    """Return the identifier prefix of the client devices and entities."""
    return f"{entry.entry_id}_client_"


@callback
def async_client_entity_ids(hass: HomeAssistant, entry: ConfigEntry) -> list[str]:
    """Return the entity ids of all client entities of the entry."""
    registry = er.async_get(hass)
    prefix = _client_identifier_prefix(entry)
    return [
        item.entity_id
        for item in er.async_entries_for_config_entry(registry, entry.entry_id)
        if item.unique_id.startswith(prefix)
    ]


@callback
def async_remove_client_devices(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Remove the client devices and their entities of the entry."""
    registry = dr.async_get(hass)
    prefix = _client_identifier_prefix(entry)
    for device in dr.async_entries_for_config_entry(registry, entry.entry_id):
        if any(
            domain == DOMAIN and identifier.startswith(prefix)
            for domain, identifier in device.identifiers
        ):
            registry.async_remove_device(device.id)


@callback
def async_apply_entity_generation(
    hass: HomeAssistant, entry: ConfigEntry, generation: int
) -> None:
    """Give the client entities a fresh entity id with a generation suffix."""
    registry = er.async_get(hass)
    prefix = _client_identifier_prefix(entry)
    suffix = f"_{generation}"
    previous = f"_{generation - 1}"
    for item in er.async_entries_for_config_entry(registry, entry.entry_id):
        if not item.unique_id.startswith(prefix) or item.entity_id.endswith(suffix):
            continue
        domain, _, object_id = item.entity_id.partition(".")
        if generation > 2 and object_id.endswith(previous):
            object_id = object_id[: -len(previous)]
        new_entity_id = f"{domain}.{object_id}{suffix}"
        counter = 2
        while registry.async_get(new_entity_id) is not None:
            new_entity_id = f"{domain}.{object_id}{suffix}_{counter}"
            counter += 1
        registry.async_update_entity(item.entity_id, new_entity_id=new_entity_id)
