"""Constants for the KeyHelp integration."""

from __future__ import annotations

DOMAIN = "keyhelp"
MANUFACTURER = "KeyHelp"
API_PATH = "/api/v2"
CONFIG_ENTRY_VERSION = 2

CONF_HOST = "host"
CONF_API_KEY = "api_key"
CONF_VERIFY_SSL = "verify_ssl"
CONF_SCAN_INTERVAL = "scan_interval"
CONF_CLIENTS_INTERVAL = "clients_interval"
CONF_TRAFFIC_INTERVAL = "traffic_interval"
CONF_ENABLE_CLIENTS = "enable_clients"
CONF_ENABLE_BACKUPS = "enable_backups"
CONF_ENABLE_FAIL2BAN = "enable_fail2ban"

# Internal option keys. They are not part of the options form.
CONF_CLIENT_HISTORY_IDS = "client_history_ids"
CONF_CLIENT_ENTITY_GENERATION = "client_entity_generation"
# Stores the generation that was already applied to the entity ids, so that the
# next generation is only applied once.
CONF_CLIENT_ENTITY_GENERATION_STATE = "client_entity_generation_state"
CONF_CLIENT_PENDING_PURGE_IDS = "client_pending_purge_ids"

DEFAULT_SCAN_INTERVAL = 60
DEFAULT_CLIENTS_INTERVAL = 300
DEFAULT_TRAFFIC_INTERVAL = 900
DEFAULT_OPS_INTERVAL = 120

MIN_SCAN_INTERVAL = 30
MAX_SCAN_INTERVAL = 600
MIN_CLIENTS_INTERVAL = 60
MAX_CLIENTS_INTERVAL = 3600
MIN_TRAFFIC_INTERVAL = 60
MAX_TRAFFIC_INTERVAL = 86400

DEFAULT_VERIFY_SSL = True

# Status codes of the API. The code 0 means "unknown" and is reported as an
# unknown state instead of a value of its own.
STATUS_MAP: dict[int, str] = {
    1: "okay",
    2: "error",
    3: "config_new",
    4: "config_update",
}
STATUS_OPTIONS: list[str] = [STATUS_MAP[index] for index in sorted(STATUS_MAP)]

RESOURCE_KEYS: tuple[str, ...] = (
    "disk_space",
    "files",
    "traffic",
    "domains",
    "subdomains",
    "email_accounts",
    "email_addresses",
    "email_forwardings",
    "databases",
    "ftp_users",
    "scheduled_tasks",
)

BYTE_RESOURCES: frozenset[str] = frozenset({"disk_space", "traffic"})

SECRET_KEYS: frozenset[str] = frozenset(
    {
        "api_key",
        "password",
        "password_hash",
        "password_hash_os",
        "private_key",
        # The username is the account name of a client, not a display name, and
        # it is treated as personal data in diagnostics.
        "username",
    }
)

FAILED_BACKUP_STATES: frozenset[str] = frozenset({"finished_unclean", "canceled"})