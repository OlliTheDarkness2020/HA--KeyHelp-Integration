"""Tests for the KeyHelp setup and the client options."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

from aioresponses import aioresponses

from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import device_registry as dr, entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components import keyhelp as keyhelp_init
from custom_components.keyhelp import config_flow as keyhelp_config_flow
from custom_components.keyhelp.const import (
    CONF_API_KEY,
    CONF_CLIENT_ENTITY_GENERATION,
    CONF_CLIENT_ENTITY_GENERATION_STATE,
    CONF_CLIENT_HISTORY_IDS,
    CONF_CLIENT_PENDING_PURGE_IDS,
    CONF_ENABLE_BACKUPS,
    CONF_ENABLE_CLIENTS,
    CONF_ENABLE_FAIL2BAN,
    CONF_HOST,
    CONF_VERIFY_SSL,
    CONFIG_ENTRY_VERSION,
    DOMAIN,
)

from .conftest import SERVER_PAYLOAD

BASE = "https://keyhelp.example.com/api/v2"

ENTRY_DATA = {
    CONF_HOST: "keyhelp.example.com",
    CONF_API_KEY: "secret",
    CONF_VERIFY_SSL: True,
}
OPTIONS = {
    CONF_ENABLE_CLIENTS: True,
    CONF_ENABLE_BACKUPS: False,
    CONF_ENABLE_FAIL2BAN: False,
}
CLIENTS = [{"id": 1, "username": "muster", "status": 1, "is_suspended": False}]
STATS = {
    "disk_space": {"value": 500, "max": 1000},
    "domains": {"value": 2, "max": 5},
}
TRAFFIC = {"http": {"in": 10, "out": 20, "requests": 7}}


def _mock_api(mock: aioresponses) -> None:
    """Mock the endpoints used during setup and reloads."""
    mock.get(f"{BASE}/server", payload=SERVER_PAYLOAD, repeat=True)
    mock.get(f"{BASE}/clients", payload=CLIENTS, repeat=True)
    mock.get(f"{BASE}/clients/1/stats", payload=STATS, repeat=True)
    mock.get(f"{BASE}/clients/1/traffic", payload=TRAFFIC, repeat=True)


async def _async_setup(
    hass, options: dict | None = None, version: int = CONFIG_ENTRY_VERSION
) -> MockConfigEntry:
    """Set up an entry with mocked requests."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        data=ENTRY_DATA,
        options=options or dict(OPTIONS),
        entry_id="test",
        version=version,
    )
    entry.add_to_hass(hass)
    with aioresponses() as mock:
        _mock_api(mock)
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
    return entry


def _client_devices(hass, entry: MockConfigEntry) -> list[dr.DeviceEntry]:
    """Return the client devices of the entry."""
    registry = dr.async_get(hass)
    prefix = f"{entry.entry_id}_client_"
    return [
        device
        for device in dr.async_entries_for_config_entry(registry, entry.entry_id)
        if any(
            domain == DOMAIN and identifier.startswith(prefix)
            for domain, identifier in device.identifiers
        )
    ]


def _server_device(hass, entry: MockConfigEntry) -> dr.DeviceEntry | None:
    """Return the server device of the entry."""
    registry = dr.async_get(hass)
    for device in dr.async_entries_for_config_entry(registry, entry.entry_id):
        if (DOMAIN, entry.entry_id) in device.identifiers:
            return device
    return None


def _client_entities(hass, entry: MockConfigEntry) -> list[er.RegistryEntry]:
    """Return the client entities of the entry.

    The unique id of a client entity names the client ("test_client_1_status"),
    the entity id may start with the host name of the server instead.
    """
    registry = er.async_get(hass)
    prefix = f"{entry.entry_id}_client_"
    return [
        item
        for item in er.async_entries_for_config_entry(registry, entry.entry_id)
        if item.unique_id.startswith(prefix)
    ]


def _client_entity_ids(hass, entry: MockConfigEntry) -> list[str]:
    """Return the sorted entity ids of the client entities."""
    return sorted(item.entity_id for item in _client_entities(hass, entry))


async def _async_start_options(hass, entry: MockConfigEntry) -> dict:
    """Start the options flow and return the init form."""
    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "init"
    return result


async def _async_disable_clients(hass, entry: MockConfigEntry, delete: bool) -> dict:
    """Disable the client monitoring through the options flow."""
    result = await _async_start_options(hass, entry)
    with aioresponses() as mock:
        _mock_api(mock)
        result = await hass.config_entries.options.async_configure(
            result["flow_id"], {CONF_ENABLE_CLIENTS: False}
        )
        assert result["type"] is FlowResultType.FORM
        assert result["step_id"] == "delete_history"
        result = await hass.config_entries.options.async_configure(
            result["flow_id"], {"delete_history": delete}
        )
        await hass.async_block_till_done()
    return result


async def _async_finish_commit(hass, result: dict) -> dict:
    """Accept the terms of a new client entity generation."""
    assert result["step_id"] == "commit"
    result = await hass.config_entries.options.async_configure(result["flow_id"], {})
    await hass.async_block_till_done()
    return result


async def _async_enable_clients(hass, entry: MockConfigEntry, continue_history: bool) -> dict:
    """Enable the client monitoring through the options flow."""
    result = await _async_start_options(hass, entry)
    with aioresponses() as mock:
        _mock_api(mock)
        result = await hass.config_entries.options.async_configure(
            result["flow_id"], {CONF_ENABLE_CLIENTS: True}
        )
        if result.get("step_id") == "continue_history":
            result = await hass.config_entries.options.async_configure(
                result["flow_id"], {"continue_history": continue_history}
            )
        if result["type"] is FlowResultType.FORM:
            result = await _async_finish_commit(hass, result)
        await hass.async_block_till_done()
    # The reload of the entry starts from the stored options again.
    with aioresponses() as mock:
        _mock_api(mock)
        await hass.config_entries.async_reload(entry.entry_id)
        await hass.async_block_till_done()
    return result


async def test_setup_without_clients_creates_no_client_devices(hass) -> None:
    """Test that no client devices are created when monitoring is off."""
    entry = await _async_setup(hass, {**OPTIONS, CONF_ENABLE_CLIENTS: False})

    assert _client_devices(hass, entry) == []
    assert _client_entities(hass, entry) == []
    assert _server_device(hass, entry) is not None


async def test_setup_defaults_to_clients_disabled(hass) -> None:
    """Test that new entries do not monitor clients unless opted in."""
    entry = await _async_setup(
        hass, {CONF_ENABLE_BACKUPS: False, CONF_ENABLE_FAIL2BAN: False}
    )

    assert CONF_ENABLE_CLIENTS not in entry.options
    assert _client_devices(hass, entry) == []
    assert _client_entities(hass, entry) == []
    assert _server_device(hass, entry) is not None


async def test_options_flow_keeps_clients_disabled_by_default(hass) -> None:
    """Test that saving options without changes does not enable clients."""
    entry = await _async_setup(
        hass, {CONF_ENABLE_BACKUPS: False, CONF_ENABLE_FAIL2BAN: False}
    )
    result = await _async_start_options(hass, entry)
    with aioresponses() as mock:
        _mock_api(mock)
        result = await hass.config_entries.options.async_configure(
            result["flow_id"], {}
        )
        await hass.async_block_till_done()

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options[CONF_ENABLE_CLIENTS] is False
    assert _client_devices(hass, entry) == []
    assert _client_entities(hass, entry) == []


async def test_migration_keeps_old_client_default(hass) -> None:
    """Test that existing entries keep their previously active monitoring."""
    entry = await _async_setup(
        hass,
        {CONF_ENABLE_BACKUPS: False, CONF_ENABLE_FAIL2BAN: False},
        version=1,
    )

    assert entry.version == CONFIG_ENTRY_VERSION
    assert entry.options[CONF_ENABLE_CLIENTS] is True
    assert len(_client_devices(hass, entry)) == 1
    assert len(_client_entities(hass, entry)) == 13


async def test_migration_respects_explicit_disabled_clients(hass) -> None:
    """Test that migration does not re-enable an explicitly disabled option."""
    entry = await _async_setup(
        hass,
        {**OPTIONS, CONF_ENABLE_CLIENTS: False},
        version=1,
    )

    assert entry.version == CONFIG_ENTRY_VERSION
    assert entry.options[CONF_ENABLE_CLIENTS] is False
    assert _client_devices(hass, entry) == []
    assert _client_entities(hass, entry) == []


async def test_disabling_clients_removes_device_and_entities(hass) -> None:
    """Test that disabling the clients removes the client device and entities."""
    entry = await _async_setup(hass)
    assert len(_client_devices(hass, entry)) == 1
    assert len(_client_entities(hass, entry)) == 13

    with aioresponses() as mock:
        _mock_api(mock)
        hass.config_entries.async_update_entry(
            entry, options={**OPTIONS, CONF_ENABLE_CLIENTS: False}
        )
        await hass.async_block_till_done()

    assert _client_devices(hass, entry) == []
    assert _client_entities(hass, entry) == []
    assert _server_device(hass, entry) is not None


async def test_disable_clients_deletes_history(hass, monkeypatch) -> None:
    """Test the confirmation and the deletion of the client history."""
    entry = await _async_setup(hass)
    entity_ids = _client_entity_ids(hass, entry)
    delete = AsyncMock()
    setup_purge = AsyncMock()
    monkeypatch.setattr(keyhelp_config_flow, "async_delete_entity_history", delete)
    monkeypatch.setattr(keyhelp_init, "async_delete_entity_history", setup_purge)

    result = await _async_disable_clients(hass, entry, delete=True)

    assert result["type"] is FlowResultType.CREATE_ENTRY
    delete.assert_awaited_once()
    assert sorted(delete.await_args.args[1]) == entity_ids
    assert entry.options[CONF_ENABLE_CLIENTS] is False
    assert entry.options[CONF_CLIENT_HISTORY_IDS] == []
    assert sorted(entry.options[CONF_CLIENT_PENDING_PURGE_IDS]) == entity_ids
    # The reload after the flow purges the states written during unload.
    setup_purge.assert_awaited_once()
    assert sorted(setup_purge.await_args.args[1]) == entity_ids
    assert _client_devices(hass, entry) == []

    # The history is gone, so enabling the clients does not ask again.
    result = await _async_start_options(hass, entry)
    with aioresponses() as mock:
        _mock_api(mock)
        result = await hass.config_entries.options.async_configure(
            result["flow_id"], {CONF_ENABLE_CLIENTS: True}
        )
        if result["type"] is FlowResultType.FORM:
            result = await _async_finish_commit(hass, result)
        await hass.async_block_till_done()
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options[CONF_CLIENT_PENDING_PURGE_IDS] == []
    assert _client_entity_ids(hass, entry) == entity_ids


async def test_disable_clients_reports_history_delete_failure(hass, monkeypatch) -> None:
    """Test that a failed history deletion creates a visible notification."""
    entry = await _async_setup(hass)
    entity_ids = _client_entity_ids(hass, entry)
    delete = AsyncMock(return_value=False)
    setup_purge = AsyncMock(return_value=True)
    notify = MagicMock()
    monkeypatch.setattr(keyhelp_config_flow, "async_delete_entity_history", delete)
    monkeypatch.setattr(keyhelp_init, "async_delete_entity_history", setup_purge)
    monkeypatch.setattr(keyhelp_config_flow, "async_notify_history_delete_failed", notify)

    result = await _async_disable_clients(hass, entry, delete=True)

    assert result["type"] is FlowResultType.CREATE_ENTRY
    notify.assert_called_once_with(hass, entry.entry_id)
    assert sorted(entry.options[CONF_CLIENT_PENDING_PURGE_IDS]) == entity_ids


async def test_disable_clients_keeps_history(hass, monkeypatch) -> None:
    """Test that the history is kept and continued when clients return."""
    entry = await _async_setup(hass)
    entity_ids = _client_entity_ids(hass, entry)
    delete = AsyncMock()
    monkeypatch.setattr(keyhelp_config_flow, "async_delete_entity_history", delete)

    await _async_disable_clients(hass, entry, delete=False)

    delete.assert_not_awaited()
    assert sorted(entry.options[CONF_CLIENT_HISTORY_IDS]) == entity_ids
    assert entry.options[CONF_CLIENT_PENDING_PURGE_IDS] == []
    assert _client_devices(hass, entry) == []

    result = await _async_enable_clients(hass, entry, continue_history=True)

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options[CONF_ENABLE_CLIENTS] is True
    assert entry.options[CONF_CLIENT_HISTORY_IDS] == []
    assert entry.options[CONF_CLIENT_PENDING_PURGE_IDS] == []
    assert _client_entity_ids(hass, entry) == entity_ids


async def test_reenable_clients_creates_new_entity_ids(hass, monkeypatch) -> None:
    """Test that refusing to continue the history creates new entity ids."""
    entry = await _async_setup(hass)
    old_ids = _client_entity_ids(hass, entry)
    old_unique_ids = sorted(item.unique_id for item in _client_entities(hass, entry))
    await _async_disable_clients(hass, entry, delete=False)
    result = await _async_enable_clients(hass, entry, continue_history=False)

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options[CONF_CLIENT_ENTITY_GENERATION] == 2
    assert entry.options[CONF_CLIENT_ENTITY_GENERATION_STATE] == 2
    new_ids = _client_entity_ids(hass, entry)
    assert len(new_ids) == len(old_ids)
    assert all(entity_id.endswith("_2") for entity_id in new_ids)
    assert set(new_ids).isdisjoint(old_ids)
    assert sorted(item.unique_id for item in _client_entities(hass, entry)) == old_unique_ids

    # The rename is idempotent across further reloads.
    with aioresponses() as mock:
        _mock_api(mock)
        await hass.config_entries.async_reload(entry.entry_id)
        await hass.async_block_till_done()
    assert _client_entity_ids(hass, entry) == new_ids

    # A second new generation replaces the previous suffix.
    await _async_disable_clients(hass, entry, delete=False)
    result = await _async_enable_clients(hass, entry, continue_history=False)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options[CONF_CLIENT_ENTITY_GENERATION] == 3
    third_ids = _client_entity_ids(hass, entry)
    assert all(entity_id.endswith("_3") for entity_id in third_ids)
    assert set(third_ids).isdisjoint(new_ids)


async def test_generation_keeps_renamed_entity_ids(hass) -> None:
    """Test that a rename by the user is not undone on the next reload."""
    entry = await _async_setup(hass)
    await _async_disable_clients(hass, entry, delete=False)
    await _async_enable_clients(hass, entry, continue_history=False)

    registry = er.async_get(hass)
    generated = _client_entities(hass, entry)
    renamed: dict[str, str] = {}
    for item in generated[:2]:
        new_id = f"{item.entity_id}_umbenannt"
        registry.async_update_entity(item.entity_id, new_entity_id=new_id)
        renamed[item.unique_id] = new_id
    expected = sorted(
        [renamed.get(item.unique_id, item.entity_id) for item in generated]
    )
    assert _client_entity_ids(hass, entry) == expected

    with aioresponses() as mock:
        _mock_api(mock)
        await hass.config_entries.async_reload(entry.entry_id)
        await hass.async_block_till_done()

    assert _client_entity_ids(hass, entry) == expected


async def test_new_clients_get_the_generation_suffix(hass) -> None:
    """Test that clients which appear later get the generation suffix."""
    entry = await _async_setup(hass)
    await _async_disable_clients(hass, entry, delete=False)
    await _async_enable_clients(hass, entry, continue_history=False)
    assert entry.options[CONF_CLIENT_ENTITY_GENERATION] == 2

    new_client = {"id": 2, "username": "neukunde", "status": 1, "is_suspended": False}
    with aioresponses() as mock:
        mock.get(f"{BASE}/server", payload=SERVER_PAYLOAD, repeat=True)
        mock.get(f"{BASE}/clients", payload=[*CLIENTS, new_client], repeat=True)
        mock.get(f"{BASE}/clients/1/stats", payload=STATS, repeat=True)
        mock.get(f"{BASE}/clients/1/traffic", payload=TRAFFIC, repeat=True)
        mock.get(f"{BASE}/clients/2/stats", payload=STATS, repeat=True)
        mock.get(f"{BASE}/clients/2/traffic", payload=TRAFFIC, repeat=True)
        await hass.config_entries.async_reload(entry.entry_id)
        await hass.async_block_till_done()

    new_ids = [
        item.entity_id
        for item in _client_entities(hass, entry)
        if item.unique_id.startswith(f"{entry.entry_id}_client_2_")
    ]
    assert new_ids
    assert all(entity_id.endswith("_2") for entity_id in new_ids)
    assert "sensor.neukunde_status_2" in new_ids
    assert "binary_sensor.neukunde_suspended_2" in new_ids


async def test_new_clients_get_the_generation_suffix_on_first_setup(hass) -> None:
    """Test that a client which appears later gets the suffix at the next setup."""
    entry = await _async_setup(hass)
    await _async_disable_clients(hass, entry, delete=False)
    await _async_enable_clients(hass, entry, continue_history=False)

    new_client = {"id": 2, "username": "neukunde", "status": 1, "is_suspended": False}
    with aioresponses() as mock:
        mock.get(f"{BASE}/server", payload=SERVER_PAYLOAD, repeat=True)
        mock.get(f"{BASE}/clients", payload=[*CLIENTS, new_client], repeat=True)
        mock.get(f"{BASE}/clients/1/stats", payload=STATS, repeat=True)
        mock.get(f"{BASE}/clients/1/traffic", payload=TRAFFIC, repeat=True)
        mock.get(f"{BASE}/clients/2/stats", payload=STATS, repeat=True)
        mock.get(f"{BASE}/clients/2/traffic", payload=TRAFFIC, repeat=True)
        assert await hass.config_entries.async_unload(entry.entry_id)
        await hass.async_block_till_done()
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    assert "sensor.neukunde_status_2" in _client_entity_ids(hass, entry)
    assert "binary_sensor.neukunde_suspended_2" in _client_entity_ids(hass, entry)


async def test_pending_purge_ignores_foreign_entity_ids(hass, monkeypatch) -> None:
    """Test that only entities of this entry are purged on setup."""
    entry = await _async_setup(hass)
    entity_ids = _client_entity_ids(hass, entry)
    purge = AsyncMock()
    monkeypatch.setattr(keyhelp_init, "async_delete_entity_history", purge)

    with aioresponses() as mock:
        _mock_api(mock)
        hass.config_entries.async_update_entry(
            entry,
            options={
                **OPTIONS,
                CONF_ENABLE_CLIENTS: False,
                CONF_CLIENT_PENDING_PURGE_IDS: [*entity_ids, "sensor.foreign"],
            },
        )
        await hass.async_block_till_done()

    purge.assert_awaited_once()
    assert sorted(purge.await_args.args[1]) == entity_ids
    assert _client_devices(hass, entry) == []
