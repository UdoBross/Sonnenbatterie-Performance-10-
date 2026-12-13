"""Redacted diagnostics for troubleshooting."""
from __future__ import annotations

from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.const import CONF_TOKEN
from homeassistant.core import HomeAssistant

from .coordinator import SonnenCoordinator


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry
) -> dict[str, Any]:
    """Return local data for diagnosis without exposing the API token."""
    coordinator: SonnenCoordinator = entry.runtime_data
    return {
        "config": async_redact_data(dict(entry.data), {CONF_TOKEN}),
        "data": coordinator.data,
    }
