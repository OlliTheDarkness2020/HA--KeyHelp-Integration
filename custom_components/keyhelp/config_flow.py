"""Config flow for the KeyHelp integration."""

from __future__ import annotations

import asyncio
from collections.abc import Mapping
import logging
from typing import Any
from urllib.parse import urlsplit

import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

from .api import (
    FIRST_REFRESH_TIMEOUT,
    KeyHelpAuthError,
    KeyHelpClient,
    KeyHelpConnectionError,
    KeyHelpError,
    KeyHelpForbiddenError,
    KeyHelpInvalidApiKey,
    normalize_base_url,
)
from .const import (
    CONF_API_KEY,
    CONF_CLIENT_ENTITY_GENERATION,
    CONF_CLIENT_HISTORY_IDS,
    CONF_CLIENT_PENDING_PURGE_IDS,
    CONF_CLIENTS_INTERVAL,
    CONF_ENABLE_BACKUPS,
    CONF_ENABLE_CLIENTS,
    CONF_ENABLE_FAIL2BAN,
    CONF_HOST,
    CONF_SCAN_INTERVAL,
    CONF_TRAFFIC_INTERVAL,
    CONF_VERIFY_SSL,
    CONFIG_ENTRY_VERSION,
    DEFAULT_CLIENTS_INTERVAL,
    DEFAULT_SCAN_INTERVAL,
    DEFAULT_TRAFFIC_INTERVAL,
    DEFAULT_VERIFY_SSL,
    DOMAIN,
    MAX_CLIENTS_INTERVAL,
    MAX_SCAN_INTERVAL,
    MAX_TRAFFIC_INTERVAL,
    MIN_CLIENTS_INTERVAL,
    MIN_SCAN_INTERVAL,
    MIN_TRAFFIC_INTERVAL,
)
from .history import (
    async_delete_entity_history,
    async_dismiss_history_delete_failure,
    async_notify_history_delete_failed,
)
from .registry import async_client_entity_ids

_LOGGER = logging.getLogger(__name__)

_DELETE_HISTORY = "delete_history"
_CONTINUE_HISTORY = "continue_history"


def _entry_host(entry: Any) -> str | None:
    """Return the normalized host of an entry for duplicate detection."""
    try:
        host = normalize_base_url(str(entry.data.get(CONF_HOST, "")))
    except ValueError:
        return None
    return urlsplit(host).netloc.lower()


def _host_is_configured(
    hass: HomeAssistant, host: str, exclude_entry_id: str | None = None
) -> bool:
    """Check the unique id and the current host of every other entry."""
    host = host.lower()
    for other in hass.config_entries.async_entries(DOMAIN):
        if other.entry_id == exclude_entry_id:
            continue
        if (other.unique_id or "").lower() == host or _entry_host(other) == host:
            return True
    return False


def _api_key_selector() -> TextSelector:
    """Return a masked selector for API keys."""
    return TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD))


def _user_schema(
    defaults: Mapping[str, Any] | None = None,
    *,
    allow_empty_api_key: bool = False,
) -> vol.Schema:
    """Return the schema of the connection step."""
    defaults = defaults or {}
    schema: dict[Any, Any] = {}
    if CONF_HOST in defaults:
        schema[vol.Required(CONF_HOST, default=defaults[CONF_HOST])] = str
    else:
        schema[vol.Required(CONF_HOST)] = str
    # Never prefill the API key: it is a secret and must not be exposed to the
    # browser just because an entry is being reconfigured.
    api_key_marker: Any = (
        vol.Optional(CONF_API_KEY, default="")
        if allow_empty_api_key
        else vol.Required(CONF_API_KEY)
    )
    schema[api_key_marker] = _api_key_selector()
    schema[
        vol.Optional(
            CONF_VERIFY_SSL,
            default=defaults.get(CONF_VERIFY_SSL, DEFAULT_VERIFY_SSL),
        )
    ] = bool
    return vol.Schema(schema)


def _options_schema(options: Mapping[str, Any]) -> vol.Schema:
    """Return the schema of the options flow."""
    return vol.Schema(
        {
            vol.Optional(
                CONF_SCAN_INTERVAL,
                default=options.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL),
            ): vol.All(vol.Coerce(int), vol.Range(min=MIN_SCAN_INTERVAL, max=MAX_SCAN_INTERVAL)),
            vol.Optional(
                CONF_ENABLE_CLIENTS,
                default=options.get(CONF_ENABLE_CLIENTS, False),
            ): bool,
            vol.Optional(
                CONF_CLIENTS_INTERVAL,
                default=options.get(CONF_CLIENTS_INTERVAL, DEFAULT_CLIENTS_INTERVAL),
            ): vol.All(vol.Coerce(int), vol.Range(min=MIN_CLIENTS_INTERVAL, max=MAX_CLIENTS_INTERVAL)),
            vol.Optional(
                CONF_TRAFFIC_INTERVAL,
                default=options.get(CONF_TRAFFIC_INTERVAL, DEFAULT_TRAFFIC_INTERVAL),
            ): vol.All(vol.Coerce(int), vol.Range(min=MIN_TRAFFIC_INTERVAL, max=MAX_TRAFFIC_INTERVAL)),
            vol.Optional(
                CONF_ENABLE_BACKUPS,
                default=options.get(CONF_ENABLE_BACKUPS, True),
            ): bool,
            vol.Optional(
                CONF_ENABLE_FAIL2BAN,
                default=options.get(CONF_ENABLE_FAIL2BAN, True),
            ): bool,
        }
    )


async def _async_validate(
    hass: HomeAssistant,
    data: Mapping[str, Any],
) -> tuple[str, dict[str, str]]:
    """Validate the connection settings against the server."""
    try:
        client = KeyHelpClient(
            async_get_clientsession(hass),
            str(data[CONF_HOST]),
            str(data[CONF_API_KEY]),
            bool(data.get(CONF_VERIFY_SSL, DEFAULT_VERIFY_SSL)),
            request_timeout=FIRST_REFRESH_TIMEOUT,
        )
        # A form submission must not block on the full retry chain. The user
        # can resubmit immediately, and the first refresh uses the same bound.
        client.retry = False
    except KeyHelpInvalidApiKey:
        return str(data.get(CONF_HOST, "")), {"base": "invalid_api_key"}
    except ValueError:
        return str(data.get(CONF_HOST, "")), {"base": "invalid_host"}

    try:
        await client.async_ping()
    except KeyHelpAuthError:
        return client.hostname, {"base": "invalid_auth"}
    except KeyHelpForbiddenError:
        return client.hostname, {"base": "ip_not_allowed"}
    except (KeyHelpConnectionError, asyncio.TimeoutError):
        return client.hostname, {"base": "cannot_connect"}
    except KeyHelpError:
        _LOGGER.exception("Unexpected error while validating the KeyHelp API")
        return client.hostname, {"base": "unknown"}
    return client.hostname, {}


class KeyHelpConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle the config flow of the KeyHelp integration."""

    VERSION = CONFIG_ENTRY_VERSION

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Handle the initial step."""
        errors: dict[str, str] = {}
        if user_input is not None:
            unique_id, errors = await _async_validate(self.hass, user_input)
            if not errors:
                await self.async_set_unique_id(unique_id)
                self._abort_if_unique_id_configured()
                if _host_is_configured(self.hass, unique_id):
                    return self.async_abort(reason="already_configured")
                return self.async_create_entry(title=unique_id, data=user_input)
        return self.async_show_form(
            step_id="user",
            data_schema=_user_schema(user_input),
            errors=errors,
        )

    async def async_step_reauth(self, entry_data: Mapping[str, Any]) -> ConfigFlowResult:
        """Handle a reauthentication request."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self,
        user_input: dict[str, Any] | None = None,
    ) -> ConfigFlowResult:
        """Ask for a new API key."""
        entry = self.hass.config_entries.async_get_entry(self.context["entry_id"])
        if entry is None:
            return self.async_abort(reason="unknown")
        errors: dict[str, str] = {}
        if user_input is not None:
            data = {**entry.data, CONF_API_KEY: user_input[CONF_API_KEY]}
            _, errors = await _async_validate(self.hass, data)
            if not errors:
                return self.async_update_reload_and_abort(
                    entry,
                    data_updates={CONF_API_KEY: user_input[CONF_API_KEY]},
                    reason="reauth_successful",
                )
        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=vol.Schema(
                {vol.Required(CONF_API_KEY): _api_key_selector()}
            ),
            errors=errors,
        )

    async def async_step_reconfigure(
        self,
        user_input: dict[str, Any] | None = None,
    ) -> ConfigFlowResult:
        """Handle a reconfiguration of the connection settings."""
        entry = self.hass.config_entries.async_get_entry(self.context["entry_id"])
        if entry is None:
            return self.async_abort(reason="unknown")
        errors: dict[str, str] = {}
        if user_input is not None:
            data = dict(user_input)
            if not data.get(CONF_API_KEY):
                # The form intentionally does not prefill the secret. An empty
                # field keeps the key that is already stored in the entry.
                data[CONF_API_KEY] = entry.data.get(CONF_API_KEY, "")
            unique_id, errors = await _async_validate(self.hass, data)
            if not errors:
                if _host_is_configured(self.hass, unique_id, entry.entry_id):
                    return self.async_abort(reason="already_configured")
                # The unique id of an existing entry is not changed, changing it
                # would be deprecated. Only the data and the title follow the
                # new host. The host comparison above still prevents a second
                # entry for the new host.
                return self.async_update_reload_and_abort(
                    entry,
                    data=data,
                    title=unique_id,
                    reason="reconfigure_successful",
                )
        return self.async_show_form(
            step_id="reconfigure",
            data_schema=_user_schema(entry.data, allow_empty_api_key=True),
            errors=errors,
        )

    @staticmethod
    def async_get_options_flow(config_entry: Any) -> KeyHelpOptionsFlow:
        """Return the options flow."""
        return KeyHelpOptionsFlow()


class KeyHelpOptionsFlow(OptionsFlow):
    """Handle the options of a KeyHelp config entry."""

    def __init__(self) -> None:
        """Initialize the flow state."""
        super().__init__()
        self._pending: dict[str, Any] = {}
        self._client_entity_ids: list[str] = []
        self._history_ids: list[str] = []
        self._pending_purge_ids: list[str] = []
        self._generation = 0

    def _entry(self) -> Any:
        """Return the config entry this flow belongs to."""
        try:
            entry = self.config_entry
        except (AttributeError, ValueError):
            # Home Assistant before 2025.1 has no config_entry property here.
            entry = None
        if entry is not None:
            return entry
        entry_id = getattr(self, "handler", None)
        if not isinstance(entry_id, str):
            return None
        return self.hass.config_entries.async_get_entry(entry_id)

    def _finish(self) -> ConfigFlowResult:
        """Store the options including the internal client state."""
        data = dict(self._pending)
        data[CONF_CLIENT_HISTORY_IDS] = self._history_ids
        data[CONF_CLIENT_PENDING_PURGE_IDS] = self._pending_purge_ids
        data[CONF_CLIENT_ENTITY_GENERATION] = self._generation
        return self.async_create_entry(data=data)

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Manage the polling options."""
        entry = self._entry()
        options = entry.options if entry is not None else {}
        self._history_ids = [
            item
            for item in options.get(CONF_CLIENT_HISTORY_IDS) or []
            if isinstance(item, str)
        ]
        self._pending_purge_ids = [
            item
            for item in options.get(CONF_CLIENT_PENDING_PURGE_IDS) or []
            if isinstance(item, str)
        ]
        generation = options.get(CONF_CLIENT_ENTITY_GENERATION, 0)
        self._generation = generation if isinstance(generation, int) else 0
        if user_input is not None:
            self._pending = dict(user_input)
            was_enabled = bool(options.get(CONF_ENABLE_CLIENTS, False))
            now_enabled = bool(user_input.get(CONF_ENABLE_CLIENTS, False))
            if was_enabled and not now_enabled and entry is not None:
                self._client_entity_ids = async_client_entity_ids(self.hass, entry)
                if self._client_entity_ids:
                    return await self.async_step_delete_history()
            elif not was_enabled and now_enabled:
                # Enabling ends a pending cleanup of an earlier deletion.
                self._pending_purge_ids = []
                if self._history_ids:
                    return await self.async_step_continue_history()
            return self._finish()
        return self.async_show_form(
            step_id="init",
            data_schema=_options_schema(options),
        )

    async def async_step_delete_history(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask whether the history of the client entities should be deleted."""
        entry = self._entry()
        if user_input is not None:
            if user_input.get(_DELETE_HISTORY, False):
                deleted = await async_delete_entity_history(
                    self.hass, self._client_entity_ids
                )
                if entry is not None:
                    if deleted:
                        async_dismiss_history_delete_failure(
                            self.hass, entry.entry_id
                        )
                    else:
                        async_notify_history_delete_failed(
                            self.hass, entry.entry_id
                        )
                self._history_ids = []
                # The unload of the entities writes their last states after
                # this purge, repeat it on the next setup of the entry.
                self._pending_purge_ids = list(self._client_entity_ids)
            else:
                self._history_ids = list(self._client_entity_ids)
                self._pending_purge_ids = []
            return self._finish()
        return self.async_show_form(
            step_id="delete_history",
            data_schema=vol.Schema(
                {vol.Required(_DELETE_HISTORY, default=False): bool}
            ),
        )

    async def async_step_continue_history(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask whether the previous history should be continued."""
        if user_input is not None:
            if not user_input.get(_CONTINUE_HISTORY, True):
                # Start a new history with fresh entity ids.
                self._generation = max(self._generation, 1) + 1
            self._history_ids = []
            return self._finish()
        return self.async_show_form(
            step_id="continue_history",
            data_schema=vol.Schema(
                {vol.Required(_CONTINUE_HISTORY, default=True): bool}
            ),
        )
