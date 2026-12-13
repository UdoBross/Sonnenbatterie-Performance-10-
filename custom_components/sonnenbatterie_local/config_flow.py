"""Config flow for sonnenBatterie Local."""

from __future__ import annotations

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.const import CONF_HOST, CONF_TOKEN
from homeassistant.data_entry_flow import FlowResult

from .api import SonnenApiClient, SonnenApiError
from .const import DEFAULT_READ_ONLY, DOMAIN


class SonnenConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a config flow for sonnenBatterie Local."""

    VERSION = 1

    async def async_step_user(self, user_input=None) -> FlowResult:
        errors = {}
        if user_input is not None:
            host = user_input[CONF_HOST].strip()
            await self.async_set_unique_id(host.lower())
            self._abort_if_unique_id_configured()
            client = None
            try:
                client = SonnenApiClient(self.hass, host, user_input[CONF_TOKEN])
                await client.async_get_data()
            except (SonnenApiError, ValueError):
                errors["base"] = "cannot_connect"
            finally:
                # The shared Home Assistant aiohttp session is not closed here.
                client = None

            if not errors:
                return self.async_create_entry(
                    title=f"sonnenBatterie ({host})",
                    data={**user_input, CONF_HOST: host, "read_only": DEFAULT_READ_ONLY},
                )

        schema = vol.Schema(
            {
                vol.Required(CONF_HOST): str,
                vol.Required(CONF_TOKEN): str,
            }
        )
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)
