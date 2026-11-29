"""Diagnostics support for the KeyHelp integration."""

from __future__ import annotations

from typing import Any

from homeassistant.core import HomeAssistant

from . import KeyHelpConfigEntry
from .const import SECRET_KEYS


def _redact(value: Any, key: str | None = None) -> Any:
    """Redact secrets in a nested structure."""
    if key is not None and key in SECRET_KEYS:
        return "**REDACTED**"
    if isinstance(value, dict):
        return {item: _redact(entry_value, item) for item, entry_value in value.items()}
    if isinstance(value, list):
        return [_redact(item) for item in value]
    return value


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
                "client": _redact(snapshot.client),
                "stats": _redact(snapshot.stats),
                "traffic": _redact(snapshot.traffic),
            }
    return {
        "entry": {"data": _redact(dict(entry.data)), "options": dict(entry.options)},
        "server": _redact(runtime.server.data or {}),
        "clients": clients,
        "operations": _redact(runtime.ops.data or {}) if runtime.ops is not None else None,
    }