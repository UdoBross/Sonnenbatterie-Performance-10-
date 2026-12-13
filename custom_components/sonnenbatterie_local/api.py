"""Read-only client for the local sonnenBatterie JSON API v2.

The core endpoints are based on the upstream integrations' documented API use
and recorded responses. Optional diagnostic endpoints are best-effort because
availability varies by model and firmware. No write method exists in this
module.
"""
from __future__ import annotations

from ipaddress import ip_address
from typing import Any
from urllib.parse import urlparse

import aiohttp


TIMEOUT = aiohttp.ClientTimeout(total=15)


class SonnenApiError(Exception):
    """Base error for sonnenBatterie API failures."""


class SonnenConnectionError(SonnenApiError):
    """The battery cannot be reached."""


class SonnenAuthError(SonnenApiError):
    """The Auth-Token is missing or invalid."""


class SonnenForbiddenError(SonnenApiError):
    """The battery refused a request."""


def is_local_host(hostname: str) -> bool:
    """Return True only for LAN IPs and conventional local hostnames."""
    host = hostname.rstrip(".").lower()
    if host in {"localhost"} or host.endswith(".local"):
        return True
    try:
        address = ip_address(host)
    except ValueError:
        return False
    return address.is_private or address.is_loopback or address.is_link_local


def normalize_host(value: str) -> str:
    """Validate and normalize a local battery host, optionally with a port."""
    raw = value.strip()
    parsed = urlparse(raw if "://" in raw else f"http://{raw}")
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise ValueError("Enter a valid local IP address or hostname")
    if parsed.username or parsed.password or parsed.path not in {"", "/"}:
        raise ValueError("Enter only a host/IP address and optional port")
    if parsed.query or parsed.fragment or not is_local_host(parsed.hostname):
        raise ValueError("The battery address must be a private LAN address")
    return parsed.netloc


class SonnenV2Api:
    """Small async wrapper around read-only API v2 resources."""

    def __init__(
        self, host: str, token: str, session: aiohttp.ClientSession
    ) -> None:
        self._host = normalize_host(host)
        self._base = f"http://{self._host}/api/v2"
        self._session = session
        self._auth_headers = {"Auth-Token": token, "Accept": "application/json"}

    @property
    def host(self) -> str:
        """Return the validated LAN host."""
        return self._host

    async def _request(
        self, path: str, *, authenticated: bool = True
    ) -> Any:
        url = f"{self._base}/{path.lstrip('/')}"
        headers = self._auth_headers if authenticated else {
            "Accept": "application/json"
        }
        try:
            async with self._session.get(
                url,
                headers=headers,
                timeout=TIMEOUT,
                allow_redirects=False,
            ) as response:
                if response.status == 401:
                    raise SonnenAuthError(f"Auth-Token rejected for /{path}")
                if response.status == 403:
                    raise SonnenForbiddenError(f"Access forbidden for /{path}")
                if 300 <= response.status < 400:
                    raise SonnenApiError(f"Unexpected redirect from /{path}")
                response.raise_for_status()
                try:
                    return await response.json(content_type=None)
                except (ValueError, aiohttp.ContentTypeError) as err:
                    raise SonnenApiError(
                        f"Non-JSON response from /{path}"
                    ) from err
        except (SonnenAuthError, SonnenForbiddenError, SonnenApiError):
            raise
        except aiohttp.ClientResponseError as err:
            raise SonnenApiError(
                f"HTTP {err.status} while reading /{path}"
            ) from err
        except (TimeoutError, aiohttp.ClientError) as err:
            raise SonnenConnectionError(
                f"Cannot connect to local battery endpoint /{path}"
            ) from err

    async def get_status(self) -> dict[str, Any]:
        """Read main status; upstream documents this endpoint without a token."""
        data = await self._request("status", authenticated=False)
        if not isinstance(data, dict):
            raise SonnenApiError("Unexpected JSON shape from /status")
        return data

    async def get_inverter(self) -> dict[str, Any]:
        data = await self._request("inverter")
        if not isinstance(data, dict):
            raise SonnenApiError("Unexpected JSON shape from /inverter")
        return data

    async def get_powermeter(self) -> list[dict[str, Any]]:
        data = await self._request("powermeter")
        if not isinstance(data, list):
            raise SonnenApiError("Unexpected JSON shape from /powermeter")
        return [item for item in data if isinstance(item, dict)]

    async def get_battery(self) -> dict[str, Any]:
        data = await self._request("battery")
        if not isinstance(data, dict):
            raise SonnenApiError("Unexpected JSON shape from /battery")
        return data

    async def get_configurations(self) -> dict[str, Any]:
        data = await self._request("configurations")
        if not isinstance(data, dict):
            raise SonnenApiError("Unexpected JSON shape from /configurations")
        return data

    async def get_latestdata(self) -> dict[str, Any]:
        data = await self._request("latestdata")
        if not isinstance(data, dict):
            raise SonnenApiError("Unexpected JSON shape from /latestdata")
        return data

    async def get_site_limits(self) -> dict[str, Any]:
        data = await self._request("site/limits")
        if not isinstance(data, dict):
            raise SonnenApiError("Unexpected JSON shape from /site/limits")
        return data

    async def get_site_setpoint(self) -> dict[str, Any]:
        data = await self._request("site/setpoint")
        if not isinstance(data, dict):
            raise SonnenApiError("Unexpected JSON shape from /site/setpoint")
        return data
