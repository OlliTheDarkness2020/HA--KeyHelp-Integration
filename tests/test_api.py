"""Tests for the KeyHelp API client."""

from __future__ import annotations

import aiohttp
from aioresponses import aioresponses
import pytest

from homeassistant.helpers.aiohttp_client import async_get_clientsession
from yarl import URL

from custom_components.keyhelp import api as keyhelp_api
from custom_components.keyhelp.api import (
    KeyHelpApiError,
    KeyHelpAuthError,
    KeyHelpClient,
    KeyHelpConnectionError,
    KeyHelpForbiddenError,
    KeyHelpInvalidApiKey,
    KeyHelpNotFound,
    normalize_base_url,
)

from .conftest import SERVER_PAYLOAD

BASE = "https://keyhelp.example.com/api/v2"


@pytest.mark.parametrize(
    ("host", "expected"),
    [
        ("keyhelp.example.com", "https://keyhelp.example.com/api/v2"),
        ("https://keyhelp.example.com/", "https://keyhelp.example.com/api/v2"),
        ("https://keyhelp.example.com/api/v2", "https://keyhelp.example.com/api/v2"),
        ("http://10.0.0.5:8080", "http://10.0.0.5:8080/api/v2"),
        ("  keyhelp.example.com  ", "https://keyhelp.example.com/api/v2"),
    ],
)
def test_normalize_base_url(host: str, expected: str) -> None:
    """Test the normalization of user supplied hosts."""
    assert normalize_base_url(host) == expected


@pytest.mark.parametrize(
    "host",
    [
        "",
        "   ",
        "ftp://keyhelp.example.com",
        "https://",
        "https://user:pass@keyhelp.example.com",
        "http://user@keyhelp.example.com",
    ],
)
def test_normalize_base_url_invalid(host: str) -> None:
    """Test that invalid hosts are rejected."""
    with pytest.raises(ValueError):
        normalize_base_url(host)


@pytest.mark.parametrize("api_key", ["bad\nkey", "bad\rkey", "bad\x00key"])
async def test_api_key_header_control_characters_are_rejected(hass, api_key) -> None:
    """Test that control characters cannot reach the HTTP header layer."""
    with pytest.raises(KeyHelpInvalidApiKey, match="control"):
        KeyHelpClient(
            async_get_clientsession(hass),
            "keyhelp.example.com",
            api_key,
        )


async def test_ping(hass) -> None:
    """Test the ping endpoint."""
    client = KeyHelpClient(async_get_clientsession(hass), "keyhelp.example.com", "secret")
    with aioresponses() as mock:
        mock.get(f"{BASE}/ping", payload={"response": "pong"})
        assert await client.async_ping() == "pong"


async def test_redirects_are_not_followed(hass) -> None:
    """Test that a redirect cannot leak the API key to another origin."""
    client = KeyHelpClient(async_get_clientsession(hass), "keyhelp.example.com", "secret")
    with aioresponses() as mock:
        mock.get(
            f"{BASE}/ping",
            status=302,
            headers={"Location": "https://evil.example/steal"},
        )
        with pytest.raises(KeyHelpApiError) as error:
            await client.async_ping()
        assert error.value.status == 302
        assert mock.requests.get(("GET", URL("https://evil.example/steal"))) is None


async def test_invalid_api_key(hass) -> None:
    """Test that a 401 response raises an auth error."""
    client = KeyHelpClient(async_get_clientsession(hass), "keyhelp.example.com", "secret")
    with aioresponses() as mock:
        mock.get(f"{BASE}/ping", status=401, payload={"message": "Invalid API key"})
        with pytest.raises(KeyHelpAuthError):
            await client.async_ping()


async def test_ip_not_allowed(hass) -> None:
    """Test that a 403 response raises a forbidden error."""
    client = KeyHelpClient(async_get_clientsession(hass), "keyhelp.example.com", "secret")
    with aioresponses() as mock:
        mock.get(f"{BASE}/ping", status=403, payload={"message": "IP not allowed"})
        with pytest.raises(KeyHelpForbiddenError):
            await client.async_ping()


async def test_connection_error(hass) -> None:
    """Test that connection errors are translated."""
    client = KeyHelpClient(async_get_clientsession(hass), "keyhelp.example.com", "secret")
    with aioresponses() as mock:
        mock.get(f"{BASE}/ping", exception=aiohttp.ClientConnectionError("offline"))
        with pytest.raises(KeyHelpConnectionError):
            await client.async_ping()


async def test_retry_on_server_error(hass, monkeypatch: pytest.MonkeyPatch) -> None:
    """Test that transient server errors are retried."""
    monkeypatch.setattr(keyhelp_api, "RETRY_DELAYS", (0.0, 0.0))
    client = KeyHelpClient(async_get_clientsession(hass), "keyhelp.example.com", "secret")
    with aioresponses() as mock:
        mock.get(f"{BASE}/server", status=502, payload={"message": "reloading"})
        mock.get(f"{BASE}/server", payload=SERVER_PAYLOAD)
        data = await client.async_get_server()
    assert data["meta"]["hostname"] == "srv01"


async def test_post_is_not_retried_on_server_error(
    hass, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Test that a POST request is not repeated after a server error."""
    monkeypatch.setattr(keyhelp_api, "RETRY_DELAYS", (0.0, 0.0))
    client = KeyHelpClient(async_get_clientsession(hass), "keyhelp.example.com", "secret")
    with aioresponses() as mock:
        mock.post(f"{BASE}/server/reboot", status=503, payload={"message": "reloading"})
        with pytest.raises(KeyHelpApiError):
            await client.async_reboot()
        assert len(mock.requests[("POST", URL(f"{BASE}/server/reboot"))]) == 1


async def test_not_found(hass) -> None:
    """Test that a 404 response raises a not found error."""
    client = KeyHelpClient(async_get_clientsession(hass), "keyhelp.example.com", "secret")
    with aioresponses() as mock:
        mock.get(f"{BASE}/clients/99", status=404, payload={"message": "not found"})
        with pytest.raises(KeyHelpNotFound):
            await client.async_get_client(99)


async def test_unexpected_error(hass) -> None:
    """Test that other error responses raise the generic API error."""
    client = KeyHelpClient(async_get_clientsession(hass), "keyhelp.example.com", "secret")
    with aioresponses() as mock:
        mock.post(f"{BASE}/server/reboot", status=400, payload={"message": "bad request"})
        with pytest.raises(KeyHelpApiError) as error:
            await client.async_reboot()
    assert error.value.status == 400


async def test_unban_ip_encodes_address(hass) -> None:
    """Test that the IP address is URL encoded."""
    client = KeyHelpClient(async_get_clientsession(hass), "keyhelp.example.com", "secret")
    with aioresponses() as mock:
        mock.delete(f"{BASE}/fail2ban/banned-ips/2001%3A%3A1", status=204)
        await client.async_unban_ip("2001::1")
