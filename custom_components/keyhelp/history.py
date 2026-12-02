"""Helpers to delete the recorded history of KeyHelp client entities."""

from __future__ import annotations

import logging
from collections.abc import Iterable

from homeassistant.core import HomeAssistant, callback

from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)

_HISTORY_NOTIFICATION_PREFIX = f"{DOMAIN}_history_delete_failed_"


def _history_notification_id(entry_id: str) -> str:
    """Return the stable notification id for a config entry."""
    return f"{_HISTORY_NOTIFICATION_PREFIX}{entry_id}"


@callback
def async_notify_history_delete_failed(hass: HomeAssistant, entry_id: str) -> None:
    """Tell the user that the recorded history could not be deleted."""
    from homeassistant.components import persistent_notification

    persistent_notification.async_create(
        hass,
        "Der Verlauf der KeyHelp-Kundenentitäten konnte nicht vollständig "
        "gelöscht werden. Die Löschung wird beim nächsten Laden des Eintrags "
        "erneut versucht. Details stehen im Protokoll.",
        title="KeyHelp",
        notification_id=_history_notification_id(entry_id),
    )


@callback
def async_dismiss_history_delete_failure(hass: HomeAssistant, entry_id: str) -> None:
    """Remove an earlier history deletion warning."""
    from homeassistant.components import persistent_notification

    persistent_notification.async_dismiss(hass, _history_notification_id(entry_id))


async def async_delete_entity_history(
    hass: HomeAssistant, entity_ids: Iterable[str]
) -> bool:
    """Delete the states and statistics of the given entities.

    Return True when there was nothing to delete or the deletion completed,
    and False when the recorder rejected the request.
    """
    statistic_ids = list(dict.fromkeys(entity_ids))
    if not statistic_ids or "recorder" not in hass.config.components:
        return True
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
        return False
    return True
