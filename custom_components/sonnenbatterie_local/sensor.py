"""Sensor platform with conservative placeholder mappings."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.const import (
    PERCENTAGE,
    UnitOfElectricCurrent,
    UnitOfElectricPotential,
    UnitOfPower,
    UnitOfTemperature,
)
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN


@dataclass(frozen=True)
class SensorDescription:
    key: str
    name: str
    unit: str | None = None
    device_class: SensorDeviceClass | None = None
    state_class: SensorStateClass | None = SensorStateClass.MEASUREMENT


# IMPORTANT: These are candidate mappings only. Field names must be confirmed
# with real anonymized API responses before relying on the values.
SENSORS = (
    SensorDescription("status.usoc", "USOC", PERCENTAGE, SensorDeviceClass.BATTERY),
    SensorDescription("status.rsoc", "RSOC", PERCENTAGE, SensorDeviceClass.BATTERY),
    SensorDescription("status.production_w", "PV-Leistung", UnitOfPower.WATT, SensorDeviceClass.POWER),
    SensorDescription("status.consumption_w", "Hausverbrauch", UnitOfPower.WATT, SensorDeviceClass.POWER),
    SensorDescription("status.grid_feed_in_w", "Netzeinspeisung", UnitOfPower.WATT, SensorDeviceClass.POWER),
    SensorDescription("status.grid_purchase_w", "Netzbezug", UnitOfPower.WATT, SensorDeviceClass.POWER),
    SensorDescription("status.battery_charging_w", "Batterieladeleistung", UnitOfPower.WATT, SensorDeviceClass.POWER),
    SensorDescription("status.battery_discharging_w", "Batterieentladeleistung", UnitOfPower.WATT, SensorDeviceClass.POWER),
    SensorDescription("battery.soh", "Batterie SOH", PERCENTAGE),
    SensorDescription("battery.voltage", "Batteriespannung", UnitOfElectricPotential.VOLT, SensorDeviceClass.VOLTAGE),
    SensorDescription("battery.current", "Batteriestrom", UnitOfElectricCurrent.AMPERE, SensorDeviceClass.CURRENT),
    SensorDescription("battery.temperature_min", "Zelltemperatur Minimum", UnitOfTemperature.CELSIUS, SensorDeviceClass.TEMPERATURE),
    SensorDescription("battery.temperature_max", "Zelltemperatur Maximum", UnitOfTemperature.CELSIUS, SensorDeviceClass.TEMPERATURE),
)


def _get_path(data: dict[str, Any], path: str) -> Any:
    """Read a dotted path from nested dictionaries."""
    current: Any = data
    for part in path.split("."):
        if isinstance(current, dict) and part in current:
            current = current[part]
        else:
            return None
    return current


async def async_setup_entry(hass, entry, async_add_entities):
    """Set up sensor entities."""
    coordinator = hass.data[DOMAIN][entry.entry_id]["coordinator"]
    async_add_entities(
        [SonnenSensor(coordinator, entry, description) for description in SENSORS]
    )


class SonnenSensor(CoordinatorEntity, SensorEntity):
    """A sensor backed by one candidate API field."""

    def __init__(self, coordinator, entry, description: SensorDescription) -> None:
        super().__init__(coordinator)
        self._description = description
        self._attr_name = description.name
        self._attr_unique_id = f"{entry.entry_id}_{description.key.replace('.', '_')}"
        self._attr_native_unit_of_measurement = description.unit
        self._attr_device_class = description.device_class
        self._attr_state_class = description.state_class
        self._attr_has_entity_name = True
        self._attr_extra_state_attributes = {"candidate_api_field": description.key}

    @property
    def native_value(self):
        """Return the candidate value, if this path exists."""
        return _get_path(self.coordinator.data or {}, self._description.key)
