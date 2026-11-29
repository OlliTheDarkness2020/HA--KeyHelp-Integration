"""Tests for the diagnostics redaction."""

from __future__ import annotations

from types import SimpleNamespace

from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.keyhelp.const import CONF_API_KEY, CONF_HOST, CONF_VERIFY_SSL, DOMAIN
from custom_components.keyhelp.diagnostics import async_get_config_entry_diagnostics


async def test_diagnostics_redacts_secrets(hass) -> None:
    """Test that secrets are redacted and normal data is kept."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={CONF_HOST: "keyhelp.example.com", CONF_API_KEY: "secret", CONF_VERIFY_SSL: True},
        options={"client_history_ids": [], "client_entity_generation": 0},
    )
    entry.add_to_hass(hass)
    entry.runtime_data = SimpleNamespace(
        server=SimpleNamespace(data={"hostname": "srv01", "api_key": "nested-secret"}),
        clients=SimpleNamespace(
            data={
                1: SimpleNamespace(
                    client={"username": "muster", "password": "client-secret"},
                    stats={"disk_space": {"value": 500}},
                    traffic={"http": {"in": 10}},
                )
            }
        ),
        ops=SimpleNamespace(data={"backups": [], "banned_ips": []}),
    )

    result = await async_get_config_entry_diagnostics(hass, entry)

    assert result["entry"]["data"][CONF_API_KEY] == "**REDACTED**"
    assert result["entry"]["data"][CONF_HOST] == "keyhelp.example.com"
    assert result["server"]["api_key"] == "**REDACTED**"
    assert result["server"]["hostname"] == "srv01"
    assert result["clients"]["1"]["client"]["password"] == "**REDACTED**"
    assert result["clients"]["1"]["client"]["username"] == "muster"
    assert result["clients"]["1"]["stats"]["disk_space"]["value"] == 500