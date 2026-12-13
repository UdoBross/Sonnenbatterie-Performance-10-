"""Redacted diagnostics for troubleshooting."""
from __future__ import annotations

import re
from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.const import CONF_HOST, CONF_TOKEN
from homeassistant.core import HomeAssistant

from .coordinator import SonnenCoordinator

_REDACTED = "**REDACTED**"
_SENSITIVE_KEY_NAMES = {
    "token",
    "authtoken",
    "apitoken",
    "host",
    "hostname",
    "ip",
    "ipaddress",
    "mac",
    "macaddress",
    "serial",
    "serialnumber",
    "password",
    "secret",
}


def _redact_sensitive(value: Any) -> Any:
    """Recursively redact identifiers that may be present in device payloads."""
    if isinstance(value, dict):
        cleaned: dict[str, Any] = {}
        for key, item in value.items():
            normalized = re.sub(r"[^a-z0-9]", "", str(key).casefold())
            sensitive = normalized in _SENSITIVE_KEY_NAMES or any(
                fragment in normalized
                for fragment in ("serialnumber", "macaddress", "ipaddress")
            )
            cleaned[key] = _REDACTED if sensitive else _redact_sensitive(item)
        return cleaned
    if isinstance(value, list):
        return [_redact_sensitive(item) for item in value]
    return value


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry
) -> dict[str, Any]:
    """Return useful local data without tokens or hardware identifiers."""
    coordinator: SonnenCoordinator = entry.runtime_data
    safe_config = async_redact_data(
        dict(entry.data), {CONF_TOKEN, CONF_HOST}
    )
    return {
        "config": safe_config,
        "data": _redact_sensitive(coordinator.data),
    }
