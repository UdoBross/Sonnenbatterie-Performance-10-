"""Sensor platform combining the documented v2 sensor sets."""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import (
    EntityCategory,
    PERCENTAGE,
    UnitOfElectricCurrent,
    UnitOfElectricPotential,
    UnitOfEnergy,
    UnitOfFrequency,
    UnitOfPower,
    UnitOfTemperature,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.typing import StateType
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .coordinator import SonnenCoordinator
from .model import (
    derive,
    get_path,
    meter_identity,
    meter_value,
    negative_absolute,
    numeric,
    positive,
    remaining_capacity_wh,
)


@dataclass(frozen=True, kw_only=True)
class SonnenSensorDescription(SensorEntityDescription):
    """Entity description with a pure value extractor."""

    value_fn: Callable[[dict[str, Any]], StateType]
    flags_path: tuple[str, ...] | None = None


def _round(value: Any, digits: int = 2) -> StateType:
    value = numeric(value)
    return round(value, digits) if value is not None else None


def _mode(data: dict[str, Any]) -> str | None:
    raw = str(data["status"].get("OperatingMode", ""))
    return {
        "1": "manual",
        "2": "self_consumption",
        "4": "testing",
        "6": "module_extension",
        "10": "time_of_use",
        "11": "automatic_optimization",
    }.get(raw)


def _battery_care(data: dict[str, Any]) -> str | None:
    flag = _as_bool(data["status"].get("dischargeNotAllowed"))
    if flag is None:
        return None
    return "active" if flag else "inactive"


def _as_bool(value: Any) -> bool | None:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return bool(value)
    if isinstance(value, str):
        lowered = value.strip().lower()
        if lowered in {"1", "true", "on", "yes"}:
            return True
        if lowered in {"0", "false", "off", "no"}:
            return False
    return None


def _flag_count(data: dict[str, Any], path: tuple[str, ...]) -> int | None:
    value = get_path(data.get("latestdata", {}), path)
    if not isinstance(value, dict):
        return None
    return sum(flag is True for flag in value.values())


def _flagged(data: dict[str, Any], path: tuple[str, ...]) -> dict[str, Any] | None:
    value = get_path(data.get("latestdata", {}), path)
    return value if isinstance(value, dict) else None


def _meter_value_for_identity(
    data: dict[str, Any], identity: str, field: str
) -> Any:
    meters = data.get("powermeter", [])
    for current_index, meter in enumerate(meters):
        if meter_identity(current_index, meter) == identity:
            return meter_value(
                [meter],
                meter.get("deviceid"),
                meter.get("channel"),
                field,
            )
    return None


SENSORS: tuple[SonnenSensorDescription, ...] = (
    # --- Main status / energy flow -----------------------------------------
    SonnenSensorDescription(
        key="battery_state", name="Batteriezustand",
        device_class=SensorDeviceClass.ENUM,
        options=["standby", "charging", "discharging"],
        value_fn=lambda d: derive(d).get("battery_state"),
    ),
    SonnenSensorDescription(
        key="consumption", name="Hausverbrauch",
        device_class=SensorDeviceClass.POWER,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfPower.WATT,
        value_fn=lambda d: numeric(d["status"].get("Consumption_W")),
    ),
    SonnenSensorDescription(
        key="consumption_avg", name="Hausverbrauch Durchschnitt",
        device_class=SensorDeviceClass.POWER,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfPower.WATT,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value_fn=lambda d: numeric(d["status"].get("Consumption_Avg")),
    ),
    SonnenSensorDescription(
        key="production", name="PV-Erzeugung",
        device_class=SensorDeviceClass.POWER,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfPower.WATT,
        value_fn=lambda d: positive(d["status"].get("Production_W")),
    ),
    SonnenSensorDescription(
        key="grid_power", name="Netzleistung",
        device_class=SensorDeviceClass.POWER,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfPower.WATT,
        value_fn=lambda d: numeric(d["status"].get("GridFeedIn_W")),
    ),
    SonnenSensorDescription(
        key="grid_export", name="Netzeinspeisung",
        device_class=SensorDeviceClass.POWER,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfPower.WATT,
        entity_registry_enabled_default=False,
        value_fn=lambda d: positive(d["status"].get("GridFeedIn_W")),
    ),
    SonnenSensorDescription(
        key="grid_import", name="Netzbezug",
        device_class=SensorDeviceClass.POWER,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfPower.WATT,
        entity_registry_enabled_default=False,
        value_fn=lambda d: negative_absolute(d["status"].get("GridFeedIn_W")),
    ),
    SonnenSensorDescription(
        key="battery_power", name="Batterieleistung AC",
        device_class=SensorDeviceClass.POWER,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfPower.WATT,
        value_fn=lambda d: numeric(d["status"].get("Pac_total_W")),
    ),
    SonnenSensorDescription(
        key="battery_charge", name="Batterie Ladeleistung",
        device_class=SensorDeviceClass.POWER,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfPower.WATT,
        entity_registry_enabled_default=False,
        value_fn=lambda d: negative_absolute(d["status"].get("Pac_total_W")),
    ),
    SonnenSensorDescription(
        key="battery_discharge", name="Batterie Entladeleistung",
        device_class=SensorDeviceClass.POWER,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfPower.WATT,
        entity_registry_enabled_default=False,
        value_fn=lambda d: positive(d["status"].get("Pac_total_W")),
    ),
    SonnenSensorDescription(
        key="soc_user", name="Ladezustand USOC",
        device_class=SensorDeviceClass.BATTERY,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=PERCENTAGE,
        value_fn=lambda d: numeric(d["status"].get("USOC")),
    ),
    SonnenSensorDescription(
        key="soc_real", name="Ladezustand RSOC",
        device_class=SensorDeviceClass.BATTERY,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=PERCENTAGE,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value_fn=lambda d: numeric(d["status"].get("RSOC")),
    ),
    SonnenSensorDescription(
        key="remaining_capacity", name="Verbleibende Batteriekapazität",
        device_class=SensorDeviceClass.ENERGY_STORAGE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfEnergy.WATT_HOUR,
        value_fn=lambda d: remaining_capacity_wh(d["status"]),
    ),
    SonnenSensorDescription(
        key="apparent_output", name="Scheinleistung",
        native_unit_of_measurement="VA",
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value_fn=lambda d: numeric(d["status"].get("Apparent_output")),
    ),
    SonnenSensorDescription(
        key="status_timestamp", name="Status Zeitstempel",
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value_fn=lambda d: d["status"].get("Timestamp"),
    ),
    SonnenSensorDescription(
        key="system_status", name="Systemstatus",
        value_fn=lambda d: (
            value.lower()
            if isinstance((value := d["status"].get("SystemStatus")), str)
            else None
        ),
    ),
    SonnenSensorDescription(
        key="operating_mode", name="Betriebsmodus",
        device_class=SensorDeviceClass.ENUM,
        options=[
            "manual", "self_consumption", "testing",
            "module_extension", "time_of_use", "automatic_optimization",
        ],
        value_fn=_mode,
    ),
    SonnenSensorDescription(
        key="frequency", name="Netzfrequenz",
        device_class=SensorDeviceClass.FREQUENCY,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfFrequency.HERTZ,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda d: _round(d["status"].get("Fac"), 2),
    ),
    SonnenSensorDescription(
        key="voltage_ac", name="AC-Spannung",
        device_class=SensorDeviceClass.VOLTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value_fn=lambda d: _round(d["status"].get("Uac"), 1),
    ),
    SonnenSensorDescription(
        key="voltage_battery", name="Batteriespannung AC",
        device_class=SensorDeviceClass.VOLTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value_fn=lambda d: _round(d["status"].get("Ubat"), 1),
    ),
    SonnenSensorDescription(
        key="backup_buffer", name="Backup-Reserve",
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=PERCENTAGE,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda d: numeric(d["status"].get("BackupBuffer")),
    ),
    SonnenSensorDescription(
        key="battery_care", name="Batteriepflege",
        device_class=SensorDeviceClass.ENUM,
        options=["active", "inactive"],
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=_battery_care,
    ),
    # --- Inverter ----------------------------------------------------------
    SonnenSensorDescription(
        key="inverter_frequency", name="Wechselrichter Frequenz",
        device_class=SensorDeviceClass.FREQUENCY,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfFrequency.HERTZ,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda d: _round(d["inverter"].get("fac"), 2),
    ),
    SonnenSensorDescription(
        key="inverter_ac_current", name="Wechselrichter AC-Strom",
        device_class=SensorDeviceClass.CURRENT,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfElectricCurrent.AMPERE,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value_fn=lambda d: _round(d["inverter"].get("iac_total"), 2),
    ),
    SonnenSensorDescription(
        key="inverter_temperature", name="Wechselrichtertemperatur",
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda d: _round(d["inverter"].get("tmax"), 1),
    ),
    SonnenSensorDescription(
        key="pv_power_inverter", name="PV-Leistung Wechselrichter",
        device_class=SensorDeviceClass.POWER,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfPower.WATT,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value_fn=lambda d: _round(d["inverter"].get("ppv"), 1),
    ),
    SonnenSensorDescription(
        key="pv_voltage", name="PV-Spannung",
        device_class=SensorDeviceClass.VOLTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value_fn=lambda d: _round(d["inverter"].get("upv"), 1),
    ),
    SonnenSensorDescription(
        key="pv_current", name="PV-Strom",
        device_class=SensorDeviceClass.CURRENT,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfElectricCurrent.AMPERE,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value_fn=lambda d: _round(d["inverter"].get("ipv"), 2),
    ),
    # --- Battery -----------------------------------------------------------
    SonnenSensorDescription(
        key="battery_cycles", name="Batterie Ladezyklen",
        state_class=SensorStateClass.TOTAL_INCREASING,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda d: numeric(d["battery"].get("cyclecount")),
    ),
    SonnenSensorDescription(
        key="cell_temperature_max", name="Zelltemperatur Maximum",
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda d: _round(d["battery"].get("maximumcelltemperature"), 1),
    ),
    SonnenSensorDescription(
        key="cell_temperature_min", name="Zelltemperatur Minimum",
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value_fn=lambda d: _round(d["battery"].get("minimumcelltemperature"), 1),
    ),
    SonnenSensorDescription(
        key="cell_voltage_max", name="Zellspannung Maximum",
        device_class=SensorDeviceClass.VOLTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        suggested_display_precision=3,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value_fn=lambda d: _round(d["battery"].get("maximumcellvoltage"), 3),
    ),
    SonnenSensorDescription(
        key="cell_voltage_min", name="Zellspannung Minimum",
        device_class=SensorDeviceClass.VOLTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        suggested_display_precision=3,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value_fn=lambda d: _round(d["battery"].get("minimumcellvoltage"), 3),
    ),
    SonnenSensorDescription(
        key="module_voltage_max", name="Modulspannung Maximum",
        device_class=SensorDeviceClass.VOLTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value_fn=lambda d: _round(d["battery"].get("maximummoduledcvoltage"), 2),
    ),
    SonnenSensorDescription(
        key="module_voltage_min", name="Modulspannung Minimum",
        device_class=SensorDeviceClass.VOLTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value_fn=lambda d: _round(d["battery"].get("minimummoduledcvoltage"), 2),
    ),
    SonnenSensorDescription(
        key="system_dc_voltage", name="Batterie DC-Spannung",
        device_class=SensorDeviceClass.VOLTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value_fn=lambda d: _round(d["battery"].get("systemdcvoltage"), 2),
    ),
    SonnenSensorDescription(
        key="battery_current", name="Batteriestrom",
        device_class=SensorDeviceClass.CURRENT,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfElectricCurrent.AMPERE,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value_fn=lambda d: _round(d["battery"].get("systemcurrent"), 2),
    ),
    SonnenSensorDescription(
        key="charge_current_limit", name="Maximaler Ladestrom",
        device_class=SensorDeviceClass.CURRENT,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfElectricCurrent.AMPERE,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value_fn=lambda d: _round(d["battery"].get("chargecurrentlimit"), 2),
    ),
    SonnenSensorDescription(
        key="discharge_current_limit", name="Maximaler Entladestrom",
        device_class=SensorDeviceClass.CURRENT,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfElectricCurrent.AMPERE,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value_fn=lambda d: _round(d["battery"].get("dischargecurrentlimit"), 2),
    ),
    SonnenSensorDescription(
        key="full_charge_capacity_ah", name="Vollladekapazität",
        native_unit_of_measurement="Ah",
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value_fn=lambda d: _round(d["battery"].get("fullchargecapacity"), 2),
    ),
    SonnenSensorDescription(
        key="remaining_capacity_ah", name="Verbleibende Kapazität",
        native_unit_of_measurement="Ah",
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value_fn=lambda d: _round(d["battery"].get("remainingcapacity"), 2),
    ),
    SonnenSensorDescription(
        key="full_charge_capacity_wh", name="Vollladekapazität Energie",
        device_class=SensorDeviceClass.ENERGY_STORAGE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfEnergy.WATT_HOUR,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value_fn=lambda d: _round(d["battery"].get("fullchargecapacitywh"), 0),
    ),
    SonnenSensorDescription(
        key="state_of_health", name="Batteriezustand SOH",
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=PERCENTAGE,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda d: derive(d).get("state_of_health_pct"),
    ),
    # --- Configurations -----------------------------------------------------
    SonnenSensorDescription(
        key="module_capacity", name="Nennkapazität pro Batteriemodul",
        native_unit_of_measurement=UnitOfEnergy.WATT_HOUR,
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value_fn=lambda d: numeric(d["configurations"].get("CM_MarketingModuleCapacity")),
    ),
    SonnenSensorDescription(
        key="module_count", name="Anzahl Batteriemodule",
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value_fn=lambda d: numeric(d["configurations"].get("IC_BatteryModules")),
    ),
    SonnenSensorDescription(
        key="inverter_max_power", name="Maximale Wechselrichterleistung",
        device_class=SensorDeviceClass.POWER,
        native_unit_of_measurement=UnitOfPower.WATT,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda d: numeric(d["configurations"].get("IC_InverterMaxPower_w")),
    ),
    SonnenSensorDescription(
        key="installed_capacity", name="Installierte Batteriekapazität",
        device_class=SensorDeviceClass.ENERGY_STORAGE,
        native_unit_of_measurement=UnitOfEnergy.WATT_HOUR,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value_fn=lambda d: derive(d).get("installed_capacity_wh"),
    ),
    SonnenSensorDescription(
        key="software_version", name="Sonnen Softwareversion",
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value_fn=lambda d: d["configurations"].get("DE_Software"),
    ),
    SonnenSensorDescription(
        key="power_factor", name="Leistungsfaktor cos phi",
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value_fn=lambda d: d["configurations"].get("NVM_PfcFixedCosPhi"),
    ),
    # --- Optional latestdata diagnostics ----------------------------------
    SonnenSensorDescription(
        key="bms_state", name="BMS Status",
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value_fn=lambda d: get_path(d.get("latestdata", {}), ("ic_status", "statebms")),
    ),
    SonnenSensorDescription(
        key="controller_state", name="Controller Status",
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value_fn=lambda d: get_path(d.get("latestdata", {}), ("ic_status", "statecorecontrolmodule")),
    ),
    SonnenSensorDescription(
        key="inverter_state", name="Interner Wechselrichterstatus",
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value_fn=lambda d: get_path(d.get("latestdata", {}), ("ic_status", "stateinverter")),
    ),
    SonnenSensorDescription(
        key="dc_shutdown_reason", name="DC Abschaltgründe",
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        flags_path=("ic_status", "DC Shutdown Reason"),
        value_fn=lambda d: _flag_count(d, ("ic_status", "DC Shutdown Reason")),
    ),
    SonnenSensorDescription(
        key="standby_reason", name="Standby Gründe",
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        flags_path=("ic_status", "Standby Reason"),
        value_fn=lambda d: _flag_count(d, ("ic_status", "Standby Reason")),
    ),
    SonnenSensorDescription(
        key="full_charge_reason", name="Vollladung Gründe",
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        flags_path=("ic_status", "Full Charge Reason"),
        value_fn=lambda d: _flag_count(d, ("ic_status", "Full Charge Reason")),
    ),
    SonnenSensorDescription(
        key="setpoint_priority", name="Sollwert Priorität",
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        flags_path=("ic_status", "Setpoint Priority"),
        value_fn=lambda d: _flag_count(d, ("ic_status", "Setpoint Priority")),
    ),
    SonnenSensorDescription(
        key="microgrid_status", name="Microgrid Status",
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        flags_path=("ic_status", "Microgrid Status"),
        value_fn=lambda d: _flag_count(d, ("ic_status", "Microgrid Status")),
    ),
    SonnenSensorDescription(
        key="misc_status_bits", name="MISC Status Bits",
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        flags_path=("ic_status", "MISC Status Bits"),
        value_fn=lambda d: _flag_count(d, ("ic_status", "MISC Status Bits")),
    ),
    SonnenSensorDescription(
        key="system_validation", name="Systemvalidierung",
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        flags_path=("ic_status", "System Validation"),
        value_fn=lambda d: _flag_count(d, ("ic_status", "System Validation")),
    ),
    SonnenSensorDescription(
        key="eclipse_status", name="Eclipse Status",
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value_fn=lambda d: get_path(d.get("latestdata", {}), ("ic_status", "Eclipse Led", "Eclipse Status")),
    ),
    # --- Optional site API diagnostics (read-only) -------------------------
    SonnenSensorDescription(
        key="site_charge_current_limit", name="Site Ladelimit Strom",
        device_class=SensorDeviceClass.CURRENT,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfElectricCurrent.AMPERE,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value_fn=lambda d: numeric(d["site_limits"].get("i_bess_storage_max_charge_limit")),
    ),
    SonnenSensorDescription(
        key="site_discharge_current_limit", name="Site Entladelimit Strom",
        device_class=SensorDeviceClass.CURRENT,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfElectricCurrent.AMPERE,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value_fn=lambda d: numeric(d["site_limits"].get("i_bess_storage_max_discharge_limit")),
    ),
    SonnenSensorDescription(
        key="site_inverter_export_limit", name="Site Wechselrichter Exportlimit",
        device_class=SensorDeviceClass.POWER,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfPower.WATT,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value_fn=lambda d: numeric(d["site_limits"].get("p_bess_inv_max_export_limit")),
    ),
    SonnenSensorDescription(
        key="site_inverter_import_limit", name="Site Wechselrichter Importlimit",
        device_class=SensorDeviceClass.POWER,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfPower.WATT,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value_fn=lambda d: numeric(d["site_limits"].get("p_bess_inv_max_import_limit")),
    ),
    SonnenSensorDescription(
        key="site_grid_export_limit", name="Site Netz Exportlimit",
        device_class=SensorDeviceClass.POWER,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfPower.WATT,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value_fn=lambda d: numeric(d["site_limits"].get("p_gcp_max_export_limit")),
    ),
    SonnenSensorDescription(
        key="site_grid_import_limit", name="Site Netz Importlimit",
        device_class=SensorDeviceClass.POWER,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfPower.WATT,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value_fn=lambda d: numeric(d["site_limits"].get("p_gcp_max_import_limit")),
    ),
    SonnenSensorDescription(
        key="site_ac_setpoint", name="Site AC Sollwert",
        device_class=SensorDeviceClass.POWER,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfPower.WATT,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value_fn=lambda d: numeric(d["site_setpoint"].get("p_bess_inv_export_import_setpoint")),
    ),
)


PM_FIELDS: dict[str, tuple[str, Any, Any]] = {
    "w_total": ("Leistung gesamt", SensorDeviceClass.POWER, UnitOfPower.WATT),
    "w_l1": ("Leistung L1", SensorDeviceClass.POWER, UnitOfPower.WATT),
    "w_l2": ("Leistung L2", SensorDeviceClass.POWER, UnitOfPower.WATT),
    "w_l3": ("Leistung L3", SensorDeviceClass.POWER, UnitOfPower.WATT),
    "a_l1": ("Strom L1", SensorDeviceClass.CURRENT, UnitOfElectricCurrent.AMPERE),
    "a_l2": ("Strom L2", SensorDeviceClass.CURRENT, UnitOfElectricCurrent.AMPERE),
    "a_l3": ("Strom L3", SensorDeviceClass.CURRENT, UnitOfElectricCurrent.AMPERE),
    "v_l1_n": ("Spannung L1-N", SensorDeviceClass.VOLTAGE, UnitOfElectricPotential.VOLT),
    "v_l2_n": ("Spannung L2-N", SensorDeviceClass.VOLTAGE, UnitOfElectricPotential.VOLT),
    "v_l3_n": ("Spannung L3-N", SensorDeviceClass.VOLTAGE, UnitOfElectricPotential.VOLT),
    "kwh_imported": ("Energie Bezug", SensorDeviceClass.ENERGY, UnitOfEnergy.KILO_WATT_HOUR),
    "kwh_exported": ("Energie Einspeisung", SensorDeviceClass.ENERGY, UnitOfEnergy.KILO_WATT_HOUR),
}


async def async_setup_entry(
    hass: HomeAssistant,
    entry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up static sensors and add power meter entities when discovered."""
    coordinator: SonnenCoordinator = entry.runtime_data
    async_add_entities(
        SonnenSensor(coordinator, description, entry.entry_id)
        for description in SENSORS
    )

    known_meters: set[str] = set()

    @callback
    def add_new_meters() -> None:
        new_entities: list[SonnenSensor] = []
        meters = (coordinator.data or {}).get("powermeter", [])
        for index, meter in enumerate(meters):
            identity = meter_identity(index, meter)
            if identity in known_meters:
                continue
            known_meters.add(identity)
            direction = str(meter.get("direction", "Zähler")).capitalize()
            channel = meter.get("channel", index + 1)
            for field, (label, device_class, unit) in PM_FIELDS.items():
                key = f"powermeter_{identity}_{field}".replace("-", "_")
                state_class = (
                    SensorStateClass.TOTAL_INCREASING
                    if field.startswith("kwh_")
                    else SensorStateClass.MEASUREMENT
                )
                description = SonnenSensorDescription(
                    key=key,
                    name=f"{direction} Kanal {channel} {label}",
                    device_class=device_class,
                    state_class=state_class,
                    native_unit_of_measurement=unit,
                    entity_category=EntityCategory.DIAGNOSTIC,
                    entity_registry_enabled_default=False,
                    suggested_display_precision=3 if field.startswith("kwh_") else 2,
                    value_fn=lambda data, _identity=identity, _field=field: _meter_value_for_identity(data, _identity, _field),
                )
                new_entities.append(
                    SonnenSensor(coordinator, description, entry.entry_id)
                )
        if new_entities:
            async_add_entities(new_entities)

    add_new_meters()
    entry.async_on_unload(coordinator.async_add_listener(add_new_meters))


class SonnenSensor(CoordinatorEntity[SonnenCoordinator], SensorEntity):
    """Sensor entity backed by the shared coordinator."""

    entity_description: SonnenSensorDescription
    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: SonnenCoordinator,
        description: SonnenSensorDescription,
        entry_id: str,
    ) -> None:
        super().__init__(coordinator)
        self.entity_description = description
        self._attr_unique_id = f"{entry_id}_{description.key}"
        self._attr_device_info = coordinator.device_info

    @property
    def native_value(self) -> StateType:
        """Return the extracted value, leaving missing fields unknown."""
        return self.entity_description.value_fn(self.coordinator.data or {})

    @property
    def available(self) -> bool:
        """Optional endpoint failures must not mark unrelated sensors unavailable."""
        return super().available and self.native_value is not None

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        """Expose full diagnostic flag maps without hiding the useful count."""
        if self.entity_description.flags_path is None:
            return None
        flags = _flagged(self.coordinator.data or {}, self.entity_description.flags_path)
        return {"flags": flags} if flags is not None else None
