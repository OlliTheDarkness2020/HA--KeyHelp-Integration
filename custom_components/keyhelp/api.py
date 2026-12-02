"""Asynchronous client for the KeyHelp REST API v2."""

from __future__ import annotations

import asyncio
from collections.abc import Mapping
import json
from typing import Any
from urllib.parse import quote, urlsplit, urlunsplit

import aiohttp

from .const import API_PATH

REQUEST_TIMEOUT = aiohttp.ClientTimeout(total=30)
RETRY_STATUSES = frozenset({500, 502, 503, 504})
RETRY_DELAYS = (1.0, 3.0)
# Retrying is only safe for methods that can be repeated without changing the
# result. A POST such as the reboot request must not be sent twice.
RETRY_METHODS = frozenset({"GET", "HEAD", "PUT", "DELETE"})
# Short timeout for the first refresh so an unreachable server does not block
# the Home Assistant bootstrap for the full retry chain.
FIRST_REFRESH_TIMEOUT = aiohttp.ClientTimeout(total=15)


class KeyHelpError(Exception):
    """Base exception for KeyHelp API errors."""


class KeyHelpConnectionError(KeyHelpError):
    """Raised when the KeyHelp server cannot be reached."""


class KeyHelpAuthError(KeyHelpError):
    """Raised when the API key is missing or invalid (HTTP 401)."""


class KeyHelpForbiddenError(KeyHelpError):
    """Raised when the API key is not allowed for this IP address (HTTP 403)."""


class KeyHelpInvalidApiKey(KeyHelpError, ValueError):
    """Raised when an API key cannot be safely sent in an HTTP header."""


class KeyHelpApiError(KeyHelpError):
    """Raised for any other error response of the API."""

    def __init__(self, status: int, code: str | None, message: str | None) -> None:
        """Initialize the error."""
        self.status = status
        self.code = code
        self.message = message or ""
        detail = message or code or "unknown error"
        super().__init__(f"HTTP {status}: {detail}")


class KeyHelpNotFound(KeyHelpApiError):
    """Raised when the requested resource does not exist (HTTP 404)."""


def _validate_api_key(api_key: str) -> str:
    """Reject API keys that cannot be safely encoded as a header value."""
    if not isinstance(api_key, str):
        raise KeyHelpInvalidApiKey("API key must be a string")
    if any(ord(char) < 0x20 or ord(char) == 0x7F for char in api_key):
        raise KeyHelpInvalidApiKey("API key contains control characters")
    return api_key


def normalize_base_url(host: str) -> str:
    """Normalize a user supplied host into the API base URL."""
    value = host.strip()
    if not value:
        raise ValueError("empty host")
    if "://" not in value:
        value = "https://" + value
    parts = urlsplit(value)
    if parts.scheme.lower() not in ("http", "https") or not parts.hostname:
        raise ValueError(f"invalid host: {host}")
    if parts.username is not None or parts.password is not None:
        raise ValueError("credentials in the host are not allowed")
    path = parts.path.rstrip("/")
    if not path.endswith(API_PATH):
        path = f"{path}{API_PATH}"
    return urlunsplit((parts.scheme.lower(), parts.netloc, path, "", ""))


def _code(data: Any) -> str | None:
    """Return the error code of an error payload."""
    if isinstance(data, dict):
        code = data.get("code")
        if isinstance(code, str):
            return code
    return None


def _message(data: Any) -> str | None:
    """Return the error message of an error payload."""
    if isinstance(data, dict):
        message = data.get("message")
        if isinstance(message, str):
            return message
    return None


class KeyHelpClient:
    """Small wrapper around the KeyHelp REST API."""

    def __init__(
        self,
        session: aiohttp.ClientSession,
        host: str,
        api_key: str,
        verify_ssl: bool = True,
        request_timeout: aiohttp.ClientTimeout = REQUEST_TIMEOUT,
    ) -> None:
        """Initialize the client."""
        self._session = session
        self._ssl: bool | None = None if verify_ssl else False
        self.request_timeout = request_timeout
        self.retry = True
        self.base_url = normalize_base_url(host)
        self._api_key = _validate_api_key(api_key)

    @property
    def hostname(self) -> str:
        """Return the host (including port) of the server."""
        return urlsplit(self.base_url).netloc

    @property
    def panel_url(self) -> str:
        """Return the URL of the KeyHelp panel."""
        return self.base_url[: -len(API_PATH)]

    @property
    def _headers(self) -> dict[str, str]:
        """Return the request headers."""
        return {"X-API-Key": self._api_key, "Accept": "application/json"}

    async def _send(
        self,
        method: str,
        url: str,
        params: dict[str, Any] | None,
        payload: Any,
    ) -> tuple[int, Any]:
        """Send a single request and return the status and decoded body."""
        body = {} if payload is None else {"json": payload}
        async with self._session.request(
            method,
            url,
            headers=self._headers,
            params=params,
            ssl=self._ssl,
            timeout=self.request_timeout,
            # Do not follow redirects: aiohttp keeps custom headers such as
            # X-API-Key on a cross-origin redirect, which would leak the key.
            allow_redirects=False,
            **body,
        ) as response:
            text = await response.text()
            data: Any = None
            if text.strip():
                try:
                    data = json.loads(text)
                except ValueError:
                    data = text
            return response.status, data

    async def _request(
        self,
        method: str,
        path: str,
        *,
        params: Mapping[str, Any] | None = None,
        payload: Any = None,
    ) -> Any:
        """Perform an API request and retry transient server errors."""
        url = f"{self.base_url}{path}"
        clean_params = {key: value for key, value in (params or {}).items() if value is not None}
        delays: tuple[float, ...] = (0.0,)
        if self.retry and method.upper() in RETRY_METHODS:
            delays += RETRY_DELAYS
        last_error: KeyHelpError | None = None
        for attempt, delay in enumerate(delays):
            if delay:
                await asyncio.sleep(delay)
            try:
                status, data = await self._send(method, url, clean_params or None, payload)
            except (aiohttp.ClientError, asyncio.TimeoutError) as err:
                last_error = KeyHelpConnectionError(str(err) or err.__class__.__name__)
                if attempt + 1 < len(delays):
                    continue
                raise last_error from err
            if status in RETRY_STATUSES and attempt + 1 < len(delays):
                last_error = KeyHelpApiError(status, _code(data), _message(data))
                continue
            return self._handle(status, data)
        raise last_error or KeyHelpError("request failed")

    def _handle(self, status: int, data: Any) -> Any:
        """Return the payload or raise a matching exception."""
        if 200 <= status < 300:
            return data
        message = _message(data)
        code = _code(data)
        if status == 401:
            raise KeyHelpAuthError(message or "Invalid API key")
        if status == 403:
            raise KeyHelpForbiddenError(message or "API access denied")
        if 300 <= status < 400:
            raise KeyHelpApiError(
                status, code, message or "HTTP redirects are not followed"
            )
        if status == 404:
            raise KeyHelpNotFound(status, code, message)
        raise KeyHelpApiError(status, code, message)

    async def async_ping(self) -> str:
        """Return the response of the ping endpoint."""
        data = await self._request("GET", "/ping")
        if isinstance(data, dict) and isinstance(data.get("response"), str):
            return data["response"]
        return ""

    async def async_get_server(self) -> dict[str, Any]:
        """Return the server information."""
        data = await self._request("GET", "/server")
        return data if isinstance(data, dict) else {}

    async def async_reboot(self) -> None:
        """Trigger a server reboot."""
        await self._request("POST", "/server/reboot", payload={"confirm": True})

    async def async_get_clients(self) -> list[dict[str, Any]]:
        """Return all client accounts."""
        data = await self._request("GET", "/clients")
        if not isinstance(data, list):
            return []
        return [item for item in data if isinstance(item, dict)]

    async def async_get_client(self, client_id: int) -> dict[str, Any]:
        """Return a single client account."""
        data = await self._request("GET", f"/clients/{client_id}")
        return data if isinstance(data, dict) else {}

    async def async_update_client(self, client_id: int, payload: Mapping[str, Any]) -> None:
        """Update a client account."""
        await self._request("PUT", f"/clients/{client_id}", payload=dict(payload))

    async def async_get_client_stats(self, client_id: int) -> dict[str, Any]:
        """Return the resource usage of a client account."""
        data = await self._request("GET", f"/clients/{client_id}/stats")
        return data if isinstance(data, dict) else {}

    async def async_get_client_traffic(self, client_id: int, month: str | None = None) -> dict[str, Any]:
        """Return the traffic statistics of a client account."""
        data = await self._request("GET", f"/clients/{client_id}/traffic", params={"month": month})
        return data if isinstance(data, dict) else {}

    async def async_get_domains(self, **params: Any) -> list[dict[str, Any]]:
        """Return the domains of the server."""
        data = await self._request("GET", "/domains", params=params)
        return [item for item in data if isinstance(item, dict)] if isinstance(data, list) else []

    async def async_get_backup_operations(self, **params: Any) -> list[dict[str, Any]]:
        """Return the backup operations of the server."""
        data = await self._request("GET", "/backups/operations", params=params)
        return [item for item in data if isinstance(item, dict)] if isinstance(data, list) else []

    async def async_get_banned_ips(self) -> list[dict[str, Any]]:
        """Return the banned IP addresses."""
        data = await self._request("GET", "/fail2ban/banned-ips")
        return [item for item in data if isinstance(item, dict)] if isinstance(data, list) else []

    async def async_unban_ip(self, ip_address: str) -> None:
        """Unban an IP address."""
        encoded = quote(ip_address, safe="")
        await self._request("DELETE", f"/fail2ban/banned-ips/{encoded}")

    async def async_create_login_url(self, client_id: int) -> str:
        """Return a single sign-on URL for a client account."""
        data = await self._request("GET", f"/login/{client_id}")
        if isinstance(data, dict) and isinstance(data.get("url"), str):
            return data["url"]
        raise KeyHelpApiError(200, None, "login URL missing in response")

    async def async_find_client_id(self, name: str) -> int:
        """Return the client ID for a username."""
        encoded = quote(name, safe="")
        data = await self._request("GET", f"/clients/name/{encoded}")
        if isinstance(data, dict) and isinstance(data.get("id"), int):
            return data["id"]
        raise KeyHelpNotFound(404, "404 Not Found", f"client {name} not found")