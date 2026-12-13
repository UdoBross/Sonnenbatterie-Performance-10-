"""Pure data helpers shared by entities and tests."""
from __future__ import annotations

from typing import Any


def numeric(value: Any) -> float | int | None:
    """Return a finite numeric value; bools and malformed strings are rejected."""
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return value
    if isinstance(value, str):
        try:
            number = float(value)
        except ValueError:
            return None
        return number if number == number and abs(number) != float("inf") else None
    return None


def get_path(data: Any, path: str | tuple[str, ...]) -> Any:
    """Read a nested mapping path without raising for absent optional fields."""
    parts = path.split(".") if isinstance(path, str) else path
    current = data
    for part in parts:
        if not isinstance(current, dict) or part not in current:
            return None
        current = current[part]
    return current


def positive(value: Any) -> float | int | None:
    """Return the positive part of a numeric value, or None if absent."""
    value = numeric(value)
    return max(0, value) if value is not None else None


def negative_absolute(value: Any) -> float | int | None:
    """Return the magnitude of the negative part, or None if absent."""
    value = numeric(value)
    return abs(min(0, value)) if value is not None else None


def to_int(value: Any) -> int | None:
    """Parse API values such as '3' and 3 without accepting booleans."""
    value = numeric(value)
    return int(value) if value is not None else None


def boolean(value: Any) -> bool | None:
    """Parse boolean API values represented as bools, numbers or strings."""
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


def derive(data: dict[str, Any]) -> dict[str, Any]:
    """Derive battery state, installed capacity and estimated SOH."""
    status = data.get("status", {})
    battery = data.get("battery", {})
    configurations = data.get("configurations", {})

    charging = boolean(status.get("BatteryCharging"))
    discharging = boolean(status.get("BatteryDischarging"))
    if charging is True:
        battery_state = "charging"
    elif discharging is True:
        battery_state = "discharging"
    elif charging is not None or discharging is not None:
        battery_state = "standby"
    else:
        battery_state = None

    modules = to_int(configurations.get("IC_BatteryModules"))
    module_capacity = to_int(configurations.get("CM_MarketingModuleCapacity"))
    installed_capacity = (
        modules * module_capacity if modules and module_capacity else None
    )

    full_charge_capacity = numeric(battery.get("fullchargecapacitywh"))
    explicit_soh = numeric(battery.get("stateofhealth"))
    if explicit_soh is not None:
        state_of_health = round(explicit_soh, 1)
    elif full_charge_capacity is not None and installed_capacity:
        state_of_health = round(full_charge_capacity / installed_capacity * 100, 1)
    else:
        state_of_health = None

    return {
        "battery_state": battery_state,
        "installed_capacity_wh": installed_capacity,
        "state_of_health_pct": state_of_health,
    }


def meter_identity(index: int, meter: dict[str, Any]) -> str:
    """Return a stable identity from meter attributes, with index as fallback."""
    device_id = meter.get("deviceid", index)
    channel = meter.get("channel", index)
    direction = str(meter.get("direction", "meter")).lower()
    return f"{direction}_{device_id}_{channel}"


def meter_value(
    meters: list[dict[str, Any]],
    device_id: Any,
    channel: Any,
    field: str,
) -> Any:
    """Find a meter reading by device ID and channel, not transient list order."""
    for meter in meters:
        if (
            str(meter.get("deviceid")) == str(device_id)
            and str(meter.get("channel")) == str(channel)
        ):
            return numeric(meter.get(field)) if field.startswith(("w_", "a_", "v_")) else meter.get(field)
    return None


def remaining_capacity_wh(status: dict[str, Any]) -> float | int | None:
    """Support both observed spellings used by API integrations."""
    return numeric(status.get("RemainingCapacity_W")) if status.get("RemainingCapacity_W") is not None else numeric(status.get("RemainingCapacity_Wh"))
