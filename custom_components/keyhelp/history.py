"""Helpers to delete the recorded history of KeyHelp client entities."""

from __future__ import annotations

import logging
from collections.abc import Iterable

from homeassistant.core import HomeAssistant

_LOGGER = logging.getLogger(__name__)


async def async_delete_entity_history(
    hass: HomeAssistant, entity_ids: Iterable[str]
) -> None:
    """Delete the states and statistics of the given entities."""
    statistic_ids = list(dict.fromkeys(entity_ids))
    if not statistic_ids or "recorder" not in hass.config.components:
        return
    try:
        await hass.services.async_call(
            "recorder",
            "purge_entities",
            {"entity_id": statistic_ids, "keep_days": 0},
            blocking=True,
        )
        # Imported lazily: the integration works without the recorder component.
        from homeassistant.components.recorder import get_instance

        get_instance(hass).async_clear_statistics(statistic_ids)
    except Exception:  # noqa: BLE001 - the cleanup must never break the flow
        _LOGGER.warning("Unable to delete the KeyHelp client history", exc_info=True)
