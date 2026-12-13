"""Shared polling coordinator for the local sonnenBatterie API."""
from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import Awaitable
from datetime import timedelta
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import SonnenApiError, SonnenAuthError, SonnenV2Api
from .const import (
    CONFIGURATIONS_MAX_AGE,
    DEFAULT_NAME,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
    LATESTDATA_MAX_AGE,
    SITE_DATA_MAX_AGE,
)
from .model import derive

_LOGGER = logging.getLogger(__name__)


class SonnenCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Poll required status plus optional resources without losing good data."""

    def __init__(
        self,
        hass: HomeAssistant,
        entry: ConfigEntry,
        api: SonnenV2Api,
        scan_interval: int = DEFAULT_SCAN_INTERVAL,
    ) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=timedelta(seconds=max(scan_interval, 5)),
        )
        self.config_entry = entry
        self.api = api
        self._configurations: dict[str, Any] = {}
        self._configurations_read_at: float | None = None
        self._site_read_at: float | None = None
        self._latestdata_read_at: float | None = None
        self._site_limits: dict[str, Any] = {}
        self._site_setpoint: dict[str, Any] = {}
        self._latestdata: dict[str, Any] = {}
        self._failing: set[str] = set()

    async def _async_update_data(self) -> dict[str, Any]:
        """Status is mandatory; all other endpoints are best-effort."""
        try:
            status = await self.api.get_status()
        except SonnenAuthError as err:
            raise ConfigEntryAuthFailed(str(err)) from err
        except SonnenApiError as err:
            raise UpdateFailed(str(err)) from err

        calls: dict[str, Awaitable[Any]] = {
            "inverter": self.api.get_inverter(),
            "powermeter": self.api.get_powermeter(),
            "battery": self.api.get_battery(),
        }
        now = time.monotonic()
        if (
            self._configurations_read_at is None
            or now - self._configurations_read_at >= CONFIGURATIONS_MAX_AGE
        ):
            calls["configurations"] = self.api.get_configurations()
        if (
            self._latestdata_read_at is None
            or now - self._latestdata_read_at >= LATESTDATA_MAX_AGE
        ):
            calls["latestdata"] = self.api.get_latestdata()
        if self._site_read_at is None or now - self._site_read_at >= SITE_DATA_MAX_AGE:
            calls["site_limits"] = self.api.get_site_limits()
            calls["site_setpoint"] = self.api.get_site_setpoint()

        names = list(calls)
        results = await asyncio.gather(*calls.values(), return_exceptions=True)
        resolved = dict(zip(names, results, strict=True))

        if any(isinstance(result, SonnenAuthError) for result in results):
            raise ConfigEntryAuthFailed("The sonnenBatterie rejected the Auth-Token")

        for key in ("configurations", "site_limits", "site_setpoint", "latestdata"):
            if key not in resolved:
                continue
            value = self._optional(key, resolved[key])
            if isinstance(value, dict):
                if key == "configurations":
                    self._configurations = value
                elif key == "site_limits":
                    self._site_limits = value
                elif key == "site_setpoint":
                    self._site_setpoint = value
                else:
                    self._latestdata = value
            elif key == "latestdata":
                self._latestdata = {}

            # Record attempts even when an optional endpoint is absent, so a
            # 404/500 does not cause a request on every poll cycle.
            if key == "configurations":
                self._configurations_read_at = now
            elif key in {"site_limits", "site_setpoint"}:
                self._site_read_at = now
            elif key == "latestdata":
                self._latestdata_read_at = now

        data: dict[str, Any] = {
            "status": status,
            "inverter": self._optional("inverter", resolved["inverter"]) or {},
            "powermeter": self._optional("powermeter", resolved["powermeter"]) or [],
            "battery": self._optional("battery", resolved["battery"]) or {},
            "latestdata": self._latestdata,
            "configurations": self._configurations,
            "site_limits": self._site_limits,
            "site_setpoint": self._site_setpoint,
        }
        data["derived"] = derive(data)
        return data

    def _optional(self, endpoint: str, result: Any) -> Any:
        """Keep optional API failures isolated and log recovery only once."""
        if isinstance(result, SonnenApiError):
            if endpoint not in self._failing:
                self._failing.add(endpoint)
                _LOGGER.warning(
                    "Optional sonnenBatterie endpoint /%s unavailable; its entities "
                    "remain unknown: %s",
                    endpoint.replace("_", "/"),
                    result,
                )
            return None
        if isinstance(result, BaseException):
            raise result
        if endpoint in self._failing:
            self._failing.discard(endpoint)
            _LOGGER.info("sonnenBatterie endpoint /%s recovered", endpoint)
        return result

    @property
    def device_info(self) -> DeviceInfo:
        """Identify the battery as one Home Assistant device."""
        firmware = self.data.get("configurations", {}).get("DE_Software") if self.data else None
        return DeviceInfo(
            identifiers={(DOMAIN, self.config_entry.entry_id)},
            manufacturer="sonnen",
            model="sonnenBatterie 10 Performance+",
            name=DEFAULT_NAME,
            sw_version=str(firmware) if firmware is not None else None,
            configuration_url=f"http://{self.api.host}",
        )
