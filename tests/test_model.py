"""Tests for schema helpers using the recorded v2 response sample."""
from __future__ import annotations

from custom_components.sonnenbatterie_local.model import (
    derive,
    get_path,
    meter_identity,
    meter_value,
    negative_absolute,
    numeric,
    positive,
    remaining_capacity_wh,
    to_int,
)

from . import load_responses


def test_firmware_sample_derived_values() -> None:
    data = load_responses()
    assert derive(data) == {
        "battery_state": "charging",
        "installed_capacity_wh": 6000,
        "state_of_health_pct": 95.6,
    }


def test_firmware_sample_core_measurements() -> None:
    data = load_responses()
    status = data["status"]
    assert status["Consumption_W"] == 336
    assert status["Production_W"] == 645
    assert status["GridFeedIn_W"] == 40
    assert status["Pac_total_W"] == -271
    assert status["USOC"] == 17
    assert status["RSOC"] == 21
    assert remaining_capacity_wh(status) == 1289


def test_numeric_helpers_do_not_treat_booleans_as_numbers() -> None:
    assert numeric(True) is None
    assert numeric("12.5") == 12.5
    assert numeric("not-a-number") is None
    assert positive(-4) == 0
    assert negative_absolute(-271) == 271
    assert negative_absolute(40) == 0
    assert to_int("3") == 3


def test_integer_and_string_state_flags_are_normalized() -> None:
    assert derive({"status": {"BatteryCharging": 1}})["battery_state"] == "charging"
    assert derive({"status": {"BatteryCharging": "false", "BatteryDischarging": "0"}})["battery_state"] == "standby"


def test_unknown_battery_state_flags_remain_unknown() -> None:
    assert derive({"status": {"BatteryCharging": False}})["battery_state"] is None
    assert derive({"status": {"BatteryCharging": False, "BatteryDischarging": False}})["battery_state"] == "standby"


def test_nested_path_and_missing_fields() -> None:
    payload = {"ic_status": {"controller": {"state": "ready"}}}
    assert get_path(payload, ("ic_status", "controller", "state")) == "ready"
    assert get_path(payload, ("ic_status", "missing")) is None


def test_powermeter_identity_is_stable_when_api_list_reorders() -> None:
    meters = load_responses()["powermeter"]
    production = meters[0]
    identity = meter_identity(0, production)
    reordered = list(reversed(meters))
    assert identity == meter_identity(1, reordered[1])
    assert meter_value(reordered, 0, 1, "w_total") == 644.2
    assert meter_value(reordered, 1, 2, "w_total") == 360.5
