"""Binary diagnostic sensors."""

from __future__ import annotations

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN


async def async_setup_entry(hass, entry, async_add_entities):
    """Set up binary sensors."""
    coordinator = hass.data[DOMAIN][entry.entry_id]["coordinator"]
    async_add_entities([SonnenApiAvailableSensor(coordinator, entry)])


class SonnenApiAvailableSensor(CoordinatorEntity, BinarySensorEntity):
    """Indicate whether at least one API resource responds."""

    _attr_name = "Lokale API erreichbar"
    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY

    def __init__(self, coordinator, entry):
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_api_available"
        self._attr_has_entity_name = True

    @property
    def is_on(self):
        """Return whether a candidate endpoint responded."""
        statuses = (self.coordinator.data or {}).get("_endpoint_status", {})
        return "ok" in statuses.values()

    @property
    def extra_state_attributes(self):
        """Expose endpoint availability without exposing tokens or payload data."""
        return (self.coordinator.data or {}).get("_endpoint_status", {})
