"""Binary sensors for battery state, flow flags and diagnostics."""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .coordinator import SonnenCoordinator


def _as_bool(value: Any) -> bool | None:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return bool(value)
    if isinstance(value, str):
        text = value.strip().lower()
        if text in {"1", "true", "on", "yes"}:
            return True
        if text in {"0", "false", "off", "no"}:
            return False
    return None


@dataclass(frozen=True, kw_only=True)
class SonnenBinarySensorDescription(BinarySensorEntityDescription):
    value_fn: Callable[[dict[str, Any]], bool | None]


BINARY_SENSORS: tuple[SonnenBinarySensorDescription, ...] = (
    SonnenBinarySensorDescription(
        key="system_alarm",
        name="Batteriealarm",
        device_class=BinarySensorDeviceClass.PROBLEM,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda d: _as_bool(d["battery"].get("systemalarm")),
    ),
    SonnenBinarySensorDescription(
        key="system_warning",
        name="Batteriewarnung",
        device_class=BinarySensorDeviceClass.PROBLEM,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda d: _as_bool(d["battery"].get("systemwarning")),
    ),
    SonnenBinarySensorDescription(
        key="battery_charging",
        name="Batterie lädt",
        value_fn=lambda d: _as_bool(d["status"].get("BatteryCharging")),
    ),
    SonnenBinarySensorDescription(
        key="battery_discharging",
        name="Batterie entlädt",
        value_fn=lambda d: _as_bool(d["status"].get("BatteryDischarging")),
    ),
    SonnenBinarySensorDescription(
        key="flow_consumption_battery",
        name="Hausverbrauch aus Batterie",
        value_fn=lambda d: _as_bool(d["status"].get("FlowConsumptionBattery")),
    ),
    SonnenBinarySensorDescription(
        key="flow_consumption_grid",
        name="Hausverbrauch aus Netz",
        value_fn=lambda d: _as_bool(d["status"].get("FlowConsumptionGrid")),
    ),
    SonnenBinarySensorDescription(
        key="flow_consumption_production",
        name="Direkter PV-Verbrauch",
        value_fn=lambda d: _as_bool(d["status"].get("FlowConsumptionProduction")),
    ),
    SonnenBinarySensorDescription(
        key="flow_grid_battery",
        name="Batterieladung aus Netz",
        value_fn=lambda d: _as_bool(d["status"].get("FlowGridBattery")),
    ),
    SonnenBinarySensorDescription(
        key="flow_production_battery",
        name="Batterieladung aus PV",
        value_fn=lambda d: _as_bool(d["status"].get("FlowProductionBattery")),
    ),
    SonnenBinarySensorDescription(
        key="flow_production_grid",
        name="PV-Einspeisung ins Netz",
        value_fn=lambda d: _as_bool(d["status"].get("FlowProductionGrid")),
    ),
    SonnenBinarySensorDescription(
        key="discharge_not_allowed",
        name="Entladung gesperrt",
        device_class=BinarySensorDeviceClass.LOCK,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda d: _as_bool(d["status"].get("dischargeNotAllowed")),
    ),
    SonnenBinarySensorDescription(
        key="system_installed",
        name="System installiert",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda d: _as_bool(d["status"].get("IsSystemInstalled")),
    ),
    SonnenBinarySensorDescription(
        key="generator_autostart",
        name="Generator Autostart",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda d: _as_bool(d["status"].get("generator_autostart")),
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up binary sensors."""
    coordinator: SonnenCoordinator = entry.runtime_data
    async_add_entities(
        SonnenBinarySensor(coordinator, description, entry.entry_id)
        for description in BINARY_SENSORS
    )


class SonnenBinarySensor(
    CoordinatorEntity[SonnenCoordinator], BinarySensorEntity
):
    """Binary sensor backed by one API field."""

    entity_description: SonnenBinarySensorDescription
    _attr_has_entity_name = True

    def __init__(self, coordinator, description, entry_id: str) -> None:
        super().__init__(coordinator)
        self.entity_description = description
        self._attr_unique_id = f"{entry_id}_{description.key}"
        self._attr_device_info = coordinator.device_info

    @property
    def is_on(self) -> bool | None:
        """Return the mapped flag."""
        return self.entity_description.value_fn(self.coordinator.data or {})

    @property
    def available(self) -> bool:
        return super().available and self.is_on is not None
