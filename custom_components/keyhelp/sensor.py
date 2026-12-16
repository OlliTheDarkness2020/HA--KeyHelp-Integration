"""Sensor platform for the KeyHelp integration."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import (
    PERCENTAGE,
    EntityCategory,
    UnitOfInformation,
    UnitOfTime,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.typing import StateType
from homeassistant.util import dt as dt_util

from . import KeyHelpConfigEntry
from .const import (
    BYTE_RESOURCES,
    FAILED_BACKUP_STATES,
    RESOURCE_KEYS,
    STATUS_MAP,
    STATUS_OPTIONS,
)
from .coordinator import KeyHelpBaseCoordinator
from .entity import KeyHelpClientEntity, KeyHelpEntity


@dataclass(frozen=True, kw_only=True)
class KeyHelpSensorEntityDescription(SensorEntityDescription):
    """Sensor description with a value extractor."""

    value_fn: Callable[[Any], Any] = lambda _data: None
    attributes_fn: Callable[[Any], dict[str, Any]] | None = None


def _get(data: Any, *keys: str) -> Any:
    """Return a nested value from the payload."""
    current = data
    for key in keys:
        if not isinstance(current, dict) or key not in current:
            return None
        current = current[key]
    return current


def _number(data: Any, *keys: str) -> float | None:
    """Return a nested number from the payload."""
    value = _get(data, *keys)
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    return None


def _val(*keys: str) -> Callable[[Any], Any]:
    """Return an extractor for a nested value."""

    def _extract(data: Any) -> Any:
        value = _get(data, *keys)
        if isinstance(value, (int, float, str)) and not isinstance(value, bool):
            return value
        return None

    return _extract


def _uptime(data: Any) -> float | None:
    """Return the server uptime in hours."""
    uptime = _get(data, "meta", "uptime")
    if not isinstance(uptime, dict):
        return None
    days = _number(uptime, "days") or 0
    hours = _number(uptime, "hours") or 0
    minutes = _number(uptime, "minutes") or 0
    seconds = _number(uptime, "seconds") or 0
    return round(days * 24 + hours + minutes / 60 + seconds / 3600, 2)


def _database_version(data: Any) -> str | None:
    """Return the version of the database server."""
    components = _get(data, "components")
    if not isinstance(components, dict):
        return None
    return components.get("mariadb") or components.get("mysql")


def _sensor(
    key: str,
    value_fn: Callable[[Any], Any],
    *,
    device_class: SensorDeviceClass | None = None,
    unit: str | None = None,
    state_class: SensorStateClass | None = SensorStateClass.MEASUREMENT,
    icon: str | None = None,
    entity_category: EntityCategory | None = None,
    enabled: bool = True,
    attributes_fn: Callable[[Any], dict[str, Any]] | None = None,
) -> KeyHelpSensorEntityDescription:
    """Create a sensor description."""
    return KeyHelpSensorEntityDescription(
        key=key,
        translation_key=key,
        value_fn=value_fn,
        attributes_fn=attributes_fn,
        device_class=device_class,
        native_unit_of_measurement=unit,
        state_class=state_class,
        icon=icon,
        entity_category=entity_category,
        entity_registry_enabled_default=enabled,
    )


_BYTES = {"device_class": SensorDeviceClass.DATA_SIZE, "unit": UnitOfInformation.BYTES}
_PERCENT = {"unit": PERCENTAGE, "icon": "mdi:percent"}

SERVER_SENSORS: tuple[KeyHelpSensorEntityDescription, ...] = (
    _sensor(
        "uptime",
        _uptime,
        device_class=SensorDeviceClass.DURATION,
        unit=UnitOfTime.HOURS,
        icon="mdi:clock-outline",
    ),
    _sensor("load_1m", _val("utilization", "load", "minute_1"), icon="mdi:speedometer"),
    _sensor("load_5m", _val("utilization", "load", "minute_5"), icon="mdi:speedometer"),
    _sensor("load_15m", _val("utilization", "load", "minute_15"), icon="mdi:speedometer"),
    _sensor("load_percent", _val("utilization", "load", "percent"), **_PERCENT),
    _sensor("processes", _val("utilization", "process_count"), icon="mdi:memory"),
    _sensor("emails_in_queue", _val("utilization", "emails_in_queue"), icon="mdi:email-sync"),
    _sensor("disk_used", _val("utilization", "disk_space", "used"), **_BYTES),
    _sensor("disk_free", _val("utilization", "disk_space", "free"), **_BYTES),
    _sensor("disk_used_percent", _val("utilization", "disk_space", "percent"), **_PERCENT),
    _sensor("inodes_used_percent", _val("utilization", "inodes", "percent"), **_PERCENT),
    _sensor("memory_used", _val("utilization", "memory", "used"), **_BYTES),
    _sensor("memory_used_percent", _val("utilization", "memory", "percent"), **_PERCENT),
    _sensor("swap_used_percent", _val("utilization", "swap", "percent"), **_PERCENT),
    _sensor("admins", _val("resources", "admin_accounts"), icon="mdi:account-key"),
    _sensor("clients", _val("resources", "client_accounts"), icon="mdi:account-group"),
    _sensor("domains", _val("resources", "domains"), icon="mdi:web"),
    _sensor("subdomains", _val("resources", "subdomains"), icon="mdi:web-plus"),
    _sensor("email_accounts", _val("resources", "email_accounts"), icon="mdi:email"),
    _sensor("email_addresses", _val("resources", "email_addresses"), icon="mdi:email-multiple"),
    _sensor("email_forwardings", _val("resources", "email_forwardings"), icon="mdi:email-forward"),
    _sensor("databases", _val("resources", "databases"), icon="mdi:database"),
    _sensor("ftp_users", _val("resources", "ftp_users"), icon="mdi:account-network"),
    _sensor("scheduled_tasks", _val("resources", "scheduled_tasks"), icon="mdi:calendar-clock"),
    _sensor("consumed_disk_space", _val("resources", "consumed_disk_space"), **_BYTES),
    _sensor("monthly_traffic", _val("resources", "traffic"), **_BYTES),
    _sensor("updates_available", _val("operating_system", "updates", "update_count"), icon="mdi:package-up"),
    _sensor("security_updates", _val("operating_system", "updates", "security_update_count"), icon="mdi:shield-alert"),
    _sensor(
        "panel_version",
        _val("meta", "panel_version"),
        state_class=None,
        entity_category=EntityCategory.DIAGNOSTIC,
        icon="mdi:information-outline",
    ),
    _sensor(
        "php_version",
        _val("components", "php"),
        state_class=None,
        entity_category=EntityCategory.DIAGNOSTIC,
        icon="mdi:language-php",
    ),
    _sensor(
        "database_version",
        _database_version,
        state_class=None,
        entity_category=EntityCategory.DIAGNOSTIC,
        icon="mdi:database-settings",
    ),
    _sensor(
        "kernel_version",
        _val("components", "kernel"),
        state_class=None,
        entity_category=EntityCategory.DIAGNOSTIC,
        icon="mdi:linux",
    ),
)


def _latest_backup(data: Any) -> dict[str, Any] | None:
    """Return the most recent backup operation."""
    backups = (data or {}).get("backups") if isinstance(data, dict) else None
    if isinstance(backups, list) and backups and isinstance(backups[0], dict):
        return backups[0]
    return None


def _banned_ips(data: Any) -> list[dict[str, Any]]:
    """Return the banned IP addresses."""
    banned = (data or {}).get("banned_ips") if isinstance(data, dict) else None
    return [item for item in banned if isinstance(item, dict)] if isinstance(banned, list) else []


def _last_backup_state(data: Any) -> str | None:
    """Return the state of the most recent backup operation."""
    backup = _latest_backup(data)
    state = backup.get("state") if backup else None
    return state if isinstance(state, str) else None


def _last_backup_progress(data: Any) -> float | None:
    """Return the progress of the most recent backup operation."""
    backup = _latest_backup(data)
    progress = backup.get("progress") if backup else None
    return round(float(progress) * 100, 2) if isinstance(progress, (int, float)) else None


def _parse_timestamp(value: Any) -> datetime | None:
    """Return an aware timestamp for a date-time string of the API."""
    if not isinstance(value, str):
        return None
    parsed = dt_util.parse_datetime(value)
    if parsed is None:
        return None
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=dt_util.UTC)
    return parsed


def _last_backup_ended_at(data: Any) -> Any:
    """Return the end time of the most recent backup operation."""
    backup = _latest_backup(data)
    return _parse_timestamp(backup.get("ended_at")) if backup else None


def _failed_backups(data: Any) -> int | None:
    """Return the number of failed backups of the last 24 hours."""
    backups = (data or {}).get("backups") if isinstance(data, dict) else None
    if not isinstance(backups, list):
        return None
    threshold = dt_util.utcnow() - timedelta(hours=24)
    failed = 0
    for backup in backups:
        if not isinstance(backup, dict) or backup.get("state") not in FAILED_BACKUP_STATES:
            continue
        started_at = backup.get("started_at") or backup.get("ended_at")
        parsed = _parse_timestamp(started_at)
        if parsed is None or parsed >= threshold:
            failed += 1
    return failed


def _banned_ip_attributes(data: Any) -> dict[str, Any]:
    """Return the banned IP addresses as attributes."""
    return {"banned": _banned_ips(data)}


def _banned_ip_count(data: Any) -> int | None:
    """Return the number of banned IP addresses."""
    banned = (data or {}).get("banned_ips") if isinstance(data, dict) else None
    if not isinstance(banned, list):
        return None
    return len([item for item in banned if isinstance(item, dict)])


OPS_SENSORS: tuple[KeyHelpSensorEntityDescription, ...] = (
    _sensor("banned_ips", _banned_ip_count, icon="mdi:shield-lock", attributes_fn=_banned_ip_attributes),
    _sensor("last_backup_state", _last_backup_state, state_class=None, icon="mdi:backup-restore"),
    _sensor("last_backup_progress", _last_backup_progress, unit=PERCENTAGE, icon="mdi:progress-clock"),
    _sensor(
        "last_backup_ended_at",
        _last_backup_ended_at,
        device_class=SensorDeviceClass.TIMESTAMP,
        state_class=None,
        icon="mdi:clock-check-outline",
    ),
    _sensor("failed_backups", _failed_backups, icon="mdi:backup-restore-alert"),
)


class KeyHelpServerSensor(KeyHelpEntity, SensorEntity):
    """Sensor of the KeyHelp server device."""

    entity_description: KeyHelpSensorEntityDescription

    def __init__(
        self,
        coordinator: KeyHelpBaseCoordinator,
        entry: KeyHelpConfigEntry,
        description: KeyHelpSensorEntityDescription,
    ) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator, entry)
        self.entity_description = description
        self._attr_unique_id = f"{entry.entry_id}_{description.key}"

    @property
    def native_value(self) -> StateType:
        """Return the value of the sensor."""
        return self.entity_description.value_fn(self.coordinator.data or {})

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        """Return additional attributes of the sensor."""
        if self.entity_description.attributes_fn is None:
            return None
        return self.entity_description.attributes_fn(self.coordinator.data or {})


class KeyHelpOpsSensor(KeyHelpEntity, SensorEntity):
    """Sensor of the KeyHelp server device based on the operations endpoint."""

    entity_description: KeyHelpSensorEntityDescription

    def __init__(
        self,
        coordinator: KeyHelpBaseCoordinator,
        entry: KeyHelpConfigEntry,
        server_coordinator: KeyHelpBaseCoordinator,
        description: KeyHelpSensorEntityDescription,
    ) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator, entry, server_coordinator)
        self.entity_description = description
        self._attr_unique_id = f"{entry.entry_id}_{description.key}"

    @property
    def native_value(self) -> StateType:
        """Return the value of the sensor."""
        return self.entity_description.value_fn(self.coordinator.data or {})

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        """Return additional attributes of the sensor."""
        if self.entity_description.attributes_fn is None:
            return None
        return self.entity_description.attributes_fn(self.coordinator.data or {})


class KeyHelpClientStatusSensor(KeyHelpClientEntity, SensorEntity):
    """Status sensor of a client device."""

    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = STATUS_OPTIONS
    _attr_translation_key = "status"

    def __init__(
        self,
        coordinator: KeyHelpBaseCoordinator,
        entry: KeyHelpConfigEntry,
        server_coordinator: KeyHelpBaseCoordinator,
        client_id: int,
    ) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator, entry, server_coordinator, client_id)
        self._attr_unique_id = f"{entry.entry_id}_client_{client_id}_status"

    @property
    def native_value(self) -> StateType:
        """Return the status of the client account."""
        snapshot = self._snapshot()
        if snapshot is None:
            return None
        status = snapshot.client.get("status")
        if isinstance(status, bool) or not isinstance(status, int):
            return None
        return STATUS_MAP.get(status)


class KeyHelpClientUsageSensor(KeyHelpClientEntity, SensorEntity):
    """Resource usage sensor of a client device."""

    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(
        self,
        coordinator: KeyHelpBaseCoordinator,
        entry: KeyHelpConfigEntry,
        server_coordinator: KeyHelpBaseCoordinator,
        client_id: int,
        resource: str,
    ) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator, entry, server_coordinator, client_id)
        self._resource = resource
        self._attr_translation_key = f"{resource}_usage"
        self._attr_unique_id = f"{entry.entry_id}_client_{client_id}_{resource}"
        if resource in BYTE_RESOURCES:
            self._attr_device_class = SensorDeviceClass.DATA_SIZE
            self._attr_native_unit_of_measurement = UnitOfInformation.BYTES

    def _resource_data(self) -> dict[str, Any] | None:
        """Return the usage data of this resource."""
        snapshot = self._snapshot()
        if snapshot is None:
            return None
        resource = snapshot.stats.get(self._resource)
        return resource if isinstance(resource, dict) else None

    @property
    def native_value(self) -> StateType:
        """Return the used amount of this resource."""
        resource = self._resource_data()
        value = resource.get("value") if resource else None
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            return None
        return value

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        """Return the limit and the percentage of this resource."""
        resource = self._resource_data()
        if resource is None:
            return None
        attributes: dict[str, Any] = {}
        maximum = resource.get("max")
        value = resource.get("value")
        if isinstance(maximum, (int, float)) and not isinstance(maximum, bool):
            if maximum < 0:
                attributes["unlimited"] = True
            else:
                attributes["max"] = maximum
                if isinstance(value, (int, float)) and not isinstance(value, bool) and maximum > 0:
                    attributes["percent"] = round(value / maximum * 100, 2)
        snapshot = self._snapshot()
        if self._resource == "traffic" and snapshot is not None and snapshot.traffic:
            attributes["protocols"] = snapshot.traffic
        return attributes or None


async def async_setup_entry(
    hass: HomeAssistant,
    entry: KeyHelpConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the sensor platform."""
    runtime = entry.runtime_data
    async_add_entities(
        KeyHelpServerSensor(runtime.server, entry, description)
        for description in SERVER_SENSORS
    )
    if runtime.ops is not None:
        async_add_entities(
            KeyHelpOpsSensor(runtime.ops, entry, runtime.server, description)
            for description in OPS_SENSORS
        )
    if runtime.clients is not None:
        _setup_client_entities(
            hass, entry, runtime.clients, runtime.server, async_add_entities
        )


@callback
def _setup_client_entities(
    hass: HomeAssistant,
    entry: KeyHelpConfigEntry,
    coordinator: KeyHelpBaseCoordinator,
    server_coordinator: KeyHelpBaseCoordinator,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Create entities for all clients, including clients added later."""
    known: set[int] = set()

    def _add_client_entities(client_ids: set[int]) -> None:
        """Create the entities for the given clients.

        A client that appears after the first setup is a new entity, so its
        entity id gets the suffix of the generation when it is created.
        """
        entities: list[SensorEntity] = []
        for client_id in client_ids:
            entities.append(
                KeyHelpClientStatusSensor(coordinator, entry, server_coordinator, client_id)
            )
            entities.extend(
                KeyHelpClientUsageSensor(
                    coordinator, entry, server_coordinator, client_id, resource
                )
                for resource in RESOURCE_KEYS
            )
        async_add_entities(entities)

    @callback
    def _add_new_clients() -> None:
        data = coordinator.data or {}
        new_clients = {client_id for client_id in data if client_id not in known}
        if not new_clients:
            return
        known.update(new_clients)
        _add_client_entities(new_clients)

    # The entities of the first setup are restored from the registry by their
    # unique id, so they do not get the suffix again. Only a client that
    # appears later is new.
    initial = set(coordinator.data or {})
    known.update(initial)
    _add_client_entities(initial)
    entry.async_on_unload(coordinator.async_add_listener(_add_new_clients))
    # Listeners that are added while a refresh is running are only called
    # after it, so catch up once to cover clients that appeared in between.
    _add_new_clients()