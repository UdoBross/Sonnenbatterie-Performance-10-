"""Local Home Assistant integration for sonnenBatterie API v2."""
from __future__ import annotations

from homeassistant.const import CONF_HOST, CONF_SCAN_INTERVAL, CONF_TOKEN
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import SonnenV2Api
from .const import DEFAULT_SCAN_INTERVAL, DOMAIN, PLATFORMS
from .coordinator import SonnenCoordinator


async def async_setup(hass: HomeAssistant, config: dict) -> bool:
    """Set up integration (config-entry only)."""
    return True


async def async_setup_entry(hass: HomeAssistant, entry) -> bool:
    """Set up one local sonnenBatterie."""
    api = SonnenV2Api(
        entry.data[CONF_HOST],
        entry.data[CONF_TOKEN],
        async_get_clientsession(hass),
    )
    coordinator = SonnenCoordinator(
        hass,
        entry,
        api,
        entry.data.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL),
    )
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry) -> bool:
    """Unload all platforms."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
