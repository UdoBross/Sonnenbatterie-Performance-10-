"""Read-only local sonnenBatterie API v2 client.

Endpoint paths are provisional and must be validated against anonymized
responses from the target firmware before sensor mappings are relied upon.
"""

from __future__ import annotations

import asyncio
import logging
from ipaddress import ip_address
from typing import Any
from urllib.parse import urlparse

from aiohttp import ClientError, ClientSession, ClientTimeout
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

_LOGGER = logging.getLogger(__name__)


class SonnenApiError(Exception):
    """Raised when the local sonnen API cannot be queried."""


def _is_local_host(hostname: str) -> bool:
    """Only allow private/local destinations for token-bearing requests."""
    normalized = hostname.rstrip(".").lower()
    if normalized == "localhost" or normalized.endswith(".local"):
        return True
    try:
        address = ip_address(normalized)
    except ValueError:
        # Do not resolve arbitrary DNS names here: a .local name is accepted
        # explicitly, everything else must be an IP address.
        return False
    return address.is_private or address.is_loopback or address.is_link_local


class SonnenApiClient:
    """Read-only API v2 client restricted to local HTTP(S) hosts."""

    def __init__(self, hass: HomeAssistant, host: str, token: str) -> None:
        raw_host = host.strip().rstrip("/")
        parsed = urlparse(raw_host if "://" in raw_host else f"http://{raw_host}")
        if parsed.scheme not in ("http", "https") or not parsed.hostname:
            raise ValueError("Please enter a valid local HTTP(S) host or IP address")
        if parsed.username or parsed.password or parsed.path not in ("", "/"):
            raise ValueError("Enter only a host/IP address, optionally with a port")
        if not _is_local_host(parsed.hostname):
            raise ValueError("Host must be a private LAN address or local hostname")

        self._hass = hass
        self._base_url = f"{parsed.scheme}://{parsed.netloc}"
        self._token = token
        self._session: ClientSession = async_get_clientsession(hass)
        self._lock = asyncio.Lock()

    async def async_get_data(self) -> dict[str, Any]:
        """Probe candidate read-only v2 resources and retain returned payloads.

        These paths are intentionally treated as candidates, not as a verified
        description of every sonnen firmware/API variant.
        """
        paths = {
            "configuration": "/api/v2/configuration",
            "status": "/api/v2/status",
            "power_meter": "/api/v2/powermeter",
            "battery": "/api/v2/battery",
        }
        result: dict[str, Any] = {"_endpoint_status": {}}
        headers = {"Auth-Token": self._token, "Accept": "application/json"}

        async with self._lock:
            for key, path in paths.items():
                try:
                    async with self._session.get(
                        f"{self._base_url}{path}",
                        headers=headers,
                        timeout=ClientTimeout(total=10),
                        allow_redirects=False,
                    ) as response:
                        if response.status == 404:
                            result["_endpoint_status"][key] = "not_found"
                            continue
                        if response.status in (401, 403):
                            raise SonnenApiError("API rejected the token (HTTP 401/403)")
                        if response.status in (301, 302, 307, 308):
                            raise SonnenApiError("Unexpected redirect blocked for local API request")
                        response.raise_for_status()
                        payload = await response.json(content_type=None)
                        result[key] = payload
                        result["_endpoint_status"][key] = "ok"
                except SonnenApiError:
                    raise
                except (ClientError, asyncio.TimeoutError, ValueError) as err:
                    result["_endpoint_status"][key] = type(err).__name__
                    _LOGGER.debug("sonnen API endpoint %s unavailable: %s", path, err)

        if not any(value == "ok" for value in result["_endpoint_status"].values()):
            raise SonnenApiError("No candidate API v2 endpoint responded successfully")
        return result
