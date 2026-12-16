"""Registry helpers for the KeyHelp integration."""

from __future__ import annotations

import re

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import device_registry as dr, entity_registry as er

from .const import DOMAIN

# Matches a generation suffix at the end of an object id: "_2", "_3", ...
# Home Assistant appends a duplicate counter after it when the id is taken:
# "muster_2_2", "muster_2_3". Those are not generations and are kept.
_GENERATION_PATTERN = re.compile(r"^(?P<head>.*)_(?P<generation>\d+)(?:_(?P<counter>\d+))?$")


def _client_identifier_prefix(entry: ConfigEntry) -> str:
    """Return the identifier prefix of the client devices and entities."""
    return f"{entry.entry_id}_client_"


def generation_suffix(generation: int) -> str:
    """Return the entity id suffix of a generation."""
    return f"_{generation}" if generation >= 2 else ""


def strip_generation(object_id: str) -> str:
    """Remove the suffix of an older generation from an object id.

    The object id of a client entity ends with the entity name
    ("muster_status_2"). A name the user chose may contain a number as well, so
    only a trailing ``_<generation>`` segment is removed.
    """
    match = _GENERATION_PATTERN.match(object_id)
    if match is None or match.group("counter") is not None:
        return object_id
    if int(match.group("generation")) < 2:
        return object_id
    return match.group("head")


@callback
def async_client_entity_ids(hass: HomeAssistant, entry: ConfigEntry) -> list[str]:
    """Return the entity ids of all client entities of the entry."""
    return [item.entity_id for item in _client_entities(hass, entry)]


def _client_entities(
    hass: HomeAssistant, entry: ConfigEntry
) -> list[er.RegistryEntry]:
    """Return the registry entries of the client entities of the entry.

    The unique id of a client entity names the client ("<entry>_client_1_status")
    and therefore differs from the unique id of the entities of the server, which
    only hold the entry id and the key of the entity. The entity id itself may
    start with the host name of the server instead of the client name.
    """
    registry = er.async_get(hass)
    return [
        item
        for item in er.async_entries_for_config_entry(registry, entry.entry_id)
        if item.unique_id.startswith(_client_identifier_prefix(entry))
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
def async_remove_entity_generation(
    hass: HomeAssistant, entry: ConfigEntry, generation: int
) -> None:
    """Remove the client entities of an older generation.

    Their recorded history stays; the entities are removed from the registry so
    that the recorder does not record any further state for them.
    """
    suffix = generation_suffix(generation)
    if not suffix:
        return
    registry = er.async_get(hass)
    for item in _client_entities(hass, entry):
        _, _, object_id = item.entity_id.partition(".")
        if not object_id.endswith(suffix):
            continue
        registry.async_remove(item.entity_id)
        hass.states.async_remove(item.entity_id)
