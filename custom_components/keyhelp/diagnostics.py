"""Diagnostics support for the KeyHelp integration."""

from __future__ import annotations

from typing import Any

from homeassistant.core import HomeAssistant

from . import KeyHelpConfigEntry
from .const import (
    CONF_CLIENT_HISTORY_IDS,
    CONF_CLIENT_PENDING_PURGE_IDS,
    SECRET_KEYS,
)

# The stored entity ids are derived from the client username, so they contain
# personal data as well. Only their number is reported.
_ID_LIST_KEYS = (CONF_CLIENT_HISTORY_IDS, CONF_CLIENT_PENDING_PURGE_IDS)


def _redact(value: Any, key: str | None = None) -> Any:
    """Redact secrets in a nested structure."""
    if key is not None and key in SECRET_KEYS:
        return "**REDACTED**"
    if isinstance(value, dict):
        return {item: _redact(entry_value, item) for item, entry_value in value.items()}
    if isinstance(value, list):
        return [_redact(item) for item in value]
    return value


def _options_summary(options: dict[str, Any]) -> dict[str, Any]:
    """Return the options without the entity ids of the clients."""
    summary = dict(options)
    for key in _ID_LIST_KEYS:
        if key in summary:
            value = summary[key]
            summary[key] = len(value) if isinstance(value, list) else 0
    return summary


def _client_summary(client: dict[str, Any]) -> dict[str, Any]:
    """Return a short allowlist of the client fields instead of the full record.

    The API returns personal and contact data such as the username, real name,
    an email address or a phone number. Diagnostics are shared in public issues,
    so the client record is never dumped as a whole.
    """
    summary: dict[str, Any] = {"id": client.get("id"), "status": client.get("status")}
    suspended = client.get("is_suspended")
    if isinstance(suspended, bool):
        summary["is_suspended"] = suspended
    return summary


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant,
    entry: KeyHelpConfigEntry,
) -> dict[str, Any]:
    """Return diagnostics for a config entry."""
    runtime = entry.runtime_data
    clients: dict[str, Any] = {}
    if runtime.clients is not None and runtime.clients.data:
        for client_id, snapshot in runtime.clients.data.items():
            clients[str(client_id)] = {
                "client": _client_summary(snapshot.client or {}),
                "stats": _redact(snapshot.stats),
                "traffic": _redact(snapshot.traffic),
            }
    return {
        "entry": {
            "data": _redact(dict(entry.data)),
            "options": _options_summary(dict(entry.options)),
        },
        "server": _redact(runtime.server.data or {}),
        "clients": clients,
        "operations": _redact(runtime.ops.data or {}) if runtime.ops is not None else None,
    }