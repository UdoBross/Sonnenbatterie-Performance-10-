"""Home Assistant setup tests against a replayed API response."""
from __future__ import annotations

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from . import mock_battery


async def test_setup_loads_core_sensor_platforms(
    hass: HomeAssistant,
    battery: AiohttpClientMocker,
    config_entry: MockConfigEntry,
) -> None:
    await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()

    assert config_entry.state is ConfigEntryState.LOADED
    coordinator = config_entry.runtime_data
    assert coordinator.data["status"]["Consumption_W"] == 336
    assert coordinator.data["derived"]["state_of_health_pct"] == 95.6

    registry = er.async_get(hass)
    entities = er.async_entries_for_config_entry(registry, config_entry.entry_id)
    sensor_entities = [entity for entity in entities if entity.domain == "sensor"]
    assert len(sensor_entities) >= 13 + (12 * 2)


async def test_optional_endpoint_failure_does_not_break_core_setup(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    config_entry: MockConfigEntry,
) -> None:
    mock_battery(aioclient_mock, battery={"status": 500})
    await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()

    assert config_entry.state is ConfigEntryState.LOADED
    coordinator_data = config_entry.runtime_data.data
    assert coordinator_data["status"]["Consumption_W"] == 336
    assert coordinator_data["battery"] == {}

async def test_diagnostics_redact_the_api_token(
    hass: HomeAssistant,
    battery: AiohttpClientMocker,
    config_entry: MockConfigEntry,
) -> None:
    from custom_components.sonnenbatterie_local.diagnostics import (
        async_get_config_entry_diagnostics,
    )

    await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    config_entry.runtime_data.data["diagnostic_probe"] = {
        "SerialNumber": "serial-should-not-leak",
        "MAC": "00:11:22:33:44:55",
        "IP_Address": "192.168.1.20",
    }
    diagnostics = await async_get_config_entry_diagnostics(hass, config_entry)
    assert diagnostics["config"]["token"] == "**REDACTED**"
    assert diagnostics["config"]["host"] == "**REDACTED**"
    assert diagnostics["data"]["status"]["Consumption_W"] == 336
    assert diagnostics["data"]["diagnostic_probe"] == {
        "SerialNumber": "**REDACTED**",
        "MAC": "**REDACTED**",
        "IP_Address": "**REDACTED**",
    }
