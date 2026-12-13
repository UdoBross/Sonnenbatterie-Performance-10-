"""Regression tests for the unified sensor descriptions."""
from __future__ import annotations

from custom_components.sonnenbatterie_local.binary_sensor import BINARY_SENSORS
from custom_components.sonnenbatterie_local.sensor import SENSORS

from . import load_responses


def test_core_energy_and_battery_sensors_map_recorded_response() -> None:
    data = load_responses()
    sensors = {description.key: description for description in SENSORS}

    expected = {
        "consumption": 336,
        "production": 645,
        "grid_power": 40.0,
        "battery_power": -271,
        "soc_user": 17,
        "soc_real": 21,
        "battery_cycles": 1965.0,
        "cell_temperature_max": 21.9,
        "cell_voltage_max": 3.222,
        "module_count": 3,
        "module_capacity": 2000,
        "inverter_max_power": 3000,
        "installed_capacity": 6000,
        "state_of_health": 95.6,
    }
    for key, expected_value in expected.items():
        assert sensors[key].value_fn(data) == expected_value


def test_missing_optional_site_data_stays_unknown() -> None:
    data = load_responses()
    data["site_limits"] = {}
    data["site_setpoint"] = {}
    sensors = {description.key: description for description in SENSORS}

    assert sensors["site_charge_current_limit"].value_fn(data) is None
    assert sensors["site_ac_setpoint"].value_fn(data) is None


def test_binary_flow_and_alarm_sensors_map_recorded_response() -> None:
    data = load_responses()
    data["status"]["BatteryCharging"] = True
    data["status"]["BatteryDischarging"] = False
    data["status"]["FlowConsumptionGrid"] = True
    data["battery"]["systemalarm"] = 0.0
    binary = {description.key: description for description in BINARY_SENSORS}

    assert binary["battery_charging"].value_fn(data) is True
    assert binary["battery_discharging"].value_fn(data) is False
    assert binary["flow_consumption_grid"].value_fn(data) is True
    assert binary["system_alarm"].value_fn(data) is False
