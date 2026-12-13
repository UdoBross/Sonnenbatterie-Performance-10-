"""Home Assistant setup tests against a replayed API response."""
from __future__ import annotations

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from custom_components.sonnenbatterie_local.const import DOMAIN

from . import ENTRY_DATA, HOST, mock_battery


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

    # Static sensors plus 12 dynamic measurements for each of two power meters.
    entity_ids = {
        state.entity_id for state in hass.states.async_all()
        if state.entity_id.startswith("sensor.")
    }
    assert len(entity_ids) >= 13 + (12 * 2)


async def test_optional_endpoint_failure_does_not_break_core_setup(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    config_entry: MockConfigEntry,
) -> None:
    mock_battery(aioclient_mock, battery={"status": 500})
    await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()

    assert config_entry.state is ConfigEntryState.LOADED
    assert coordinator_data := config_entry.runtime_data.data
    assert coordinator_data["status"]["Consumption_W"] == 336
    assert coordinator_data["battery"] == {}
