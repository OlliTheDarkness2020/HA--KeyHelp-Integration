"""Tests for the KeyHelp config flow."""

from __future__ import annotations

import aiohttp
from aioresponses import aioresponses

from homeassistant import config_entries
from homeassistant.data_entry_flow import FlowResultType

from custom_components.keyhelp.const import (
    CONF_API_KEY,
    CONF_CLIENTS_INTERVAL,
    CONF_ENABLE_BACKUPS,
    CONF_ENABLE_CLIENTS,
    CONF_ENABLE_FAIL2BAN,
    CONF_HOST,
    CONF_SCAN_INTERVAL,
    CONF_TRAFFIC_INTERVAL,
    CONF_VERIFY_SSL,
    DEFAULT_CLIENTS_INTERVAL,
    DEFAULT_SCAN_INTERVAL,
    DEFAULT_TRAFFIC_INTERVAL,
    DOMAIN,
)
from pytest_homeassistant_custom_component.common import MockConfigEntry

from .conftest import SERVER_PAYLOAD

BASE = "https://keyhelp.example.com/api/v2"
NEW_BASE = "https://new.example.com/api/v2"
USER_INPUT = {
    CONF_HOST: "keyhelp.example.com",
    CONF_API_KEY: "secret",
    CONF_VERIFY_SSL: True,
}
MOCK_OPTIONS = {
    CONF_ENABLE_CLIENTS: False,
    CONF_ENABLE_BACKUPS: False,
    CONF_ENABLE_FAIL2BAN: False,
}


async def _start_user_flow(hass) -> dict:
    """Start the user step of the config flow."""
    return await hass.config_entries.flow.async_init(
        DOMAIN,
        context={"source": config_entries.SOURCE_USER},
    )


async def test_user_flow(hass) -> None:
    """Test creating a config entry."""
    result = await _start_user_flow(hass)
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "user"

    with aioresponses() as mock:
        mock.get(f"{BASE}/ping", payload={"response": "pong"})
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            USER_INPUT,
        )
        await hass.async_block_till_done()

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "keyhelp.example.com"
    assert result["data"] == USER_INPUT


async def test_user_flow_invalid_auth(hass) -> None:
    """Test an invalid API key."""
    result = await _start_user_flow(hass)
    with aioresponses() as mock:
        mock.get(f"{BASE}/ping", status=401, payload={"message": "Invalid API key"})
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            USER_INPUT,
        )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "invalid_auth"}


async def test_user_flow_rejects_invalid_api_key_characters(hass) -> None:
    """Test that an API key with control characters is rejected."""
    result = await _start_user_flow(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {**USER_INPUT, CONF_API_KEY: "bad\nkey"},
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "invalid_api_key"}


async def test_user_flow_ip_not_allowed(hass) -> None:
    """Test an API key that is restricted to another IP address."""
    result = await _start_user_flow(hass)
    with aioresponses() as mock:
        mock.get(f"{BASE}/ping", status=403, payload={"message": "IP not allowed"})
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            USER_INPUT,
        )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "ip_not_allowed"}


async def test_user_flow_cannot_connect(hass) -> None:
    """Test an unreachable server."""
    result = await _start_user_flow(hass)
    with aioresponses() as mock:
        mock.get(f"{BASE}/ping", exception=aiohttp.ClientConnectionError("offline"))
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            USER_INPUT,
        )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "cannot_connect"}


async def test_user_flow_connection_test_does_not_retry(hass, monkeypatch) -> None:
    """Test that the connection check is bounded and sent only once."""
    from custom_components.keyhelp import config_flow as flow_module
    from custom_components.keyhelp.api import FIRST_REFRESH_TIMEOUT, KeyHelpClient

    calls: list[int] = []
    instances: list[KeyHelpClient] = []

    class RecordingClient(KeyHelpClient):
        def __init__(self, *args, **kwargs) -> None:
            super().__init__(*args, **kwargs)
            instances.append(self)

        async def _send(self, *args, **kwargs):
            calls.append(1)
            raise aiohttp.ClientConnectionError("offline")

    monkeypatch.setattr(flow_module, "KeyHelpClient", RecordingClient)
    hostname, errors = await flow_module._async_validate(hass, USER_INPUT)

    assert (hostname, errors) == (
        "keyhelp.example.com",
        {"base": "cannot_connect"},
    )
    assert len(calls) == 1
    assert instances[0].retry is False
    assert instances[0].request_timeout.total == FIRST_REFRESH_TIMEOUT.total


async def test_user_flow_invalid_host(hass) -> None:
    """Test an invalid host name."""
    result = await _start_user_flow(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {CONF_HOST: "ftp://keyhelp.example.com", CONF_API_KEY: "secret"},
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "invalid_host"}


async def test_user_flow_rejects_credentials_in_host(hass) -> None:
    """Test that a host with embedded credentials is rejected."""
    result = await _start_user_flow(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {CONF_HOST: "https://user:pass@keyhelp.example.com", CONF_API_KEY: "secret"},
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "invalid_host"}


async def test_reauth(hass) -> None:
    """Test updating an invalid API key."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        data=USER_INPUT,
        options=MOCK_OPTIONS,
        entry_id="test",
    )
    entry.add_to_hass(hass)

    result = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={"source": config_entries.SOURCE_REAUTH, "entry_id": entry.entry_id},
        data=entry.data,
    )
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "reauth_confirm"

    with aioresponses() as mock:
        mock.get(f"{BASE}/ping", payload={"response": "pong"}, repeat=True)
        mock.get(f"{BASE}/server", payload=SERVER_PAYLOAD, repeat=True)
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {CONF_API_KEY: "new-key"},
        )
        await hass.async_block_till_done()

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reauth_successful"
    assert entry.data[CONF_API_KEY] == "new-key"


def _api_key_field(schema) -> tuple:
    """Return the API key marker and selector from a flow schema."""
    for marker, selector in schema.schema.items():
        if getattr(marker, "schema", None) == CONF_API_KEY:
            return marker, selector
    raise AssertionError("API key field not found")


async def test_api_key_fields_are_masked_and_not_prefilled(hass) -> None:
    """Test that no form exposes or prefills the stored API key."""
    result = await _start_user_flow(hass)
    _, selector = _api_key_field(result["data_schema"])
    assert selector.config["type"] == "password"

    entry = MockConfigEntry(
        domain=DOMAIN,
        data=USER_INPUT,
        options=MOCK_OPTIONS,
        entry_id="test",
    )
    entry.add_to_hass(hass)

    result = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={"source": config_entries.SOURCE_REAUTH, "entry_id": entry.entry_id},
        data=entry.data,
    )
    _, selector = _api_key_field(result["data_schema"])
    assert selector.config["type"] == "password"

    result = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={"source": config_entries.SOURCE_RECONFIGURE, "entry_id": entry.entry_id},
    )
    marker, selector = _api_key_field(result["data_schema"])
    assert selector.config["type"] == "password"
    assert marker.default() == ""


async def test_reconfigure_keeps_api_key_when_blank(hass) -> None:
    """Test that an empty API key field keeps the stored secret."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        data=USER_INPUT,
        options=MOCK_OPTIONS,
        entry_id="test",
    )
    entry.add_to_hass(hass)

    result = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={"source": config_entries.SOURCE_RECONFIGURE, "entry_id": entry.entry_id},
    )
    with aioresponses() as mock:
        mock.get(f"{NEW_BASE}/ping", payload={"response": "pong"}, repeat=True)
        mock.get(f"{NEW_BASE}/server", payload=SERVER_PAYLOAD, repeat=True)
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {CONF_HOST: "new.example.com", CONF_VERIFY_SSL: True},
        )
        await hass.async_block_till_done()

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reconfigure_successful"
    assert entry.data[CONF_HOST] == "new.example.com"
    assert entry.data[CONF_API_KEY] == "secret"


async def test_reconfigure(hass) -> None:
    """Test changing the host of an existing entry."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        data=USER_INPUT,
        options=MOCK_OPTIONS,
        entry_id="test",
    )
    entry.add_to_hass(hass)

    result = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={"source": config_entries.SOURCE_RECONFIGURE, "entry_id": entry.entry_id},
    )
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "reconfigure"

    with aioresponses() as mock:
        mock.get(f"{NEW_BASE}/ping", payload={"response": "pong"}, repeat=True)
        mock.get(f"{NEW_BASE}/server", payload=SERVER_PAYLOAD, repeat=True)
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {**USER_INPUT, CONF_HOST: "new.example.com"},
        )
        await hass.async_block_till_done()

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reconfigure_successful"
    assert entry.data[CONF_HOST] == "new.example.com"


async def test_reconfigure_rejects_duplicate_host(hass) -> None:
    """Test that no second entry can be created for a reconfigured host."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        data=USER_INPUT,
        options=MOCK_OPTIONS,
        entry_id="test",
        unique_id="keyhelp.example.com",
    )
    entry.add_to_hass(hass)

    result = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={"source": config_entries.SOURCE_RECONFIGURE, "entry_id": entry.entry_id},
    )
    with aioresponses() as mock:
        mock.get(f"{NEW_BASE}/ping", payload={"response": "pong"}, repeat=True)
        mock.get(f"{NEW_BASE}/server", payload=SERVER_PAYLOAD, repeat=True)
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {**USER_INPUT, CONF_HOST: "new.example.com"},
        )
        await hass.async_block_till_done()

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reconfigure_successful"
    assert entry.data[CONF_HOST] == "new.example.com"
    # The unique id is intentionally unchanged, but the host is still protected.
    assert entry.unique_id == "keyhelp.example.com"

    result = await _start_user_flow(hass)
    with aioresponses() as mock:
        mock.get(f"{NEW_BASE}/ping", payload={"response": "pong"}, repeat=True)
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {**USER_INPUT, CONF_HOST: "new.example.com"},
        )

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"


async def test_options_flow(hass) -> None:
    """Test updating the options of an entry."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        data=USER_INPUT,
        options=MOCK_OPTIONS,
        entry_id="test",
    )
    entry.add_to_hass(hass)

    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "init"

    new_options = {
        CONF_SCAN_INTERVAL: 120,
        CONF_ENABLE_CLIENTS: False,
        CONF_CLIENTS_INTERVAL: DEFAULT_CLIENTS_INTERVAL,
        CONF_TRAFFIC_INTERVAL: DEFAULT_TRAFFIC_INTERVAL,
        CONF_ENABLE_BACKUPS: False,
        CONF_ENABLE_FAIL2BAN: False,
    }
    with aioresponses() as mock:
        mock.get(f"{BASE}/server", payload=SERVER_PAYLOAD, repeat=True)
        result = await hass.config_entries.options.async_configure(
            result["flow_id"],
            new_options,
        )
        await hass.async_block_till_done()

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options[CONF_SCAN_INTERVAL] == 120
    assert entry.options[CONF_ENABLE_CLIENTS] is False
    assert entry.options.get(CONF_CLIENTS_INTERVAL) == DEFAULT_CLIENTS_INTERVAL
    assert DEFAULT_SCAN_INTERVAL == 60