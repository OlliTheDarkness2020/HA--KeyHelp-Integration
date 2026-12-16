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
    assert result["clients"]["1"]["stats"]["disk_space"]["value"] == 500


async def test_diagnostics_omits_personal_client_fields(hass) -> None:
    """Test that the client record is reduced to an allowlist."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={CONF_HOST: "keyhelp.example.com", CONF_API_KEY: "secret"},
        options={},
    )
    entry.add_to_hass(hass)
    entry.runtime_data = SimpleNamespace(
        server=SimpleNamespace(data={"hostname": "srv01"}),
        clients=SimpleNamespace(
            data={
                7: SimpleNamespace(
                    client={
                        "id": 7,
                        "username": "muster",
                        "status": 1,
                        "is_suspended": False,
                        "password": "client-secret",
                        "email": "muster@example.com",
                        "first_name": "Max",
                        "last_name": "Mustermann",
                        "company": "Muster GmbH",
                        "street": "Musterweg 1",
                        "phone": "+49 30 123456",
                    },
                    stats={"files": {"value": 12, "max": 100}},
                    traffic={"http": {"in": 10, "out": 20}},
                )
            }
        ),
        ops=None,
    )

    result = await async_get_config_entry_diagnostics(hass, entry)

    client = result["clients"]["7"]["client"]
    assert client == {"id": 7, "status": 1, "is_suspended": False}
    assert result["clients"]["7"]["stats"]["files"]["value"] == 12
    assert result["clients"]["7"]["traffic"]["http"]["in"] == 10


async def test_diagnostics_omits_entity_ids_of_the_clients(hass) -> None:
    """Test that the stored entity ids do not leak the client usernames."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={CONF_HOST: "keyhelp.example.com", CONF_API_KEY: "secret"},
        options={
            "client_history_ids": ["sensor.muster_status", "sensor.muster_files"],
            "client_pending_purge_ids": ["sensor.muster_status"],
            "client_entity_generation": 2,
        },
    )
    entry.add_to_hass(hass)
    entry.runtime_data = SimpleNamespace(
        server=SimpleNamespace(data={"hostname": "srv01"}),
        clients=None,
        ops=None,
    )

    result = await async_get_config_entry_diagnostics(hass, entry)

    options = result["entry"]["options"]
    assert options["client_history_ids"] == 2
    assert options["client_pending_purge_ids"] == 1
    assert options["client_entity_generation"] == 2
    assert "muster" not in str(result)
