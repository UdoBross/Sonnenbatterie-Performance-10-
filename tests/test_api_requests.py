"""API request behaviour tests: local host, path and authentication."""
from __future__ import annotations

from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from custom_components.sonnenbatterie_local.api import SonnenV2Api

from . import HOST, TOKEN, api_url


async def test_status_is_unauthenticated_but_private_endpoints_use_token(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
) -> None:
    aioclient_mock.get(api_url("status"), json={"Consumption_W": 10})
    aioclient_mock.get(api_url("configurations"), json={"DE_Software": "1.40.5"})

    api = SonnenV2Api(HOST, TOKEN, async_get_clientsession(hass))
    await api.get_status()
    await api.get_configurations()

    calls = aioclient_mock.mock_calls
    status_call = next(call for call in calls if str(call[1]) == api_url("status"))
    config_call = next(
        call for call in calls if str(call[1]) == api_url("configurations")
    )
    assert status_call[3] == {"Accept": "application/json"}
    assert config_call[3] == {
        "Auth-Token": TOKEN,
        "Accept": "application/json",
    }
