"""Set up or reauthenticate a Veolia customer account in the UI."""

from collections.abc import Mapping
from math import isfinite
from typing import Any

import probatio

from homeassistant.config_entries import (
    SOURCE_REAUTH,
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.const import CONF_EMAIL, CONF_PASSWORD
from homeassistant.core import callback
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.selector import (
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)
from homeassistant.helpers.update_coordinator import UpdateFailed

from .const import CONF_ANNUAL_FEE, CONF_PRICE_PER_M3, DOMAIN, NAME
from .coordinator import async_login

SCHEMA = probatio.Schema(
    {
        probatio.Required(CONF_EMAIL): TextSelector(
            TextSelectorConfig(type=TextSelectorType.EMAIL)
        ),
        probatio.Required(probatio.Secret(CONF_PASSWORD)): str,
    }
)


class VeoliaConfigFlow(ConfigFlow, domain=DOMAIN):
    """Bind the entry to the subscription, not to an e-mail address."""

    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        """Configure the local tariff independently of portal credentials."""
        return VeoliaOptionsFlow()

    async def async_step_reauth(self, entry_data: Mapping[str, Any]) -> ConfigFlowResult:
        """Ask for credentials again after a confirmed authentication failure."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Use the same checks as on first setup."""
        return await self.async_step_user(user_input)

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Validate credentials and reject duplicate or different subscriptions."""
        errors: dict[str, str] = {}
        reauth = self.source == SOURCE_REAUTH
        if user_input is not None:
            credentials = {
                CONF_EMAIL: user_input[CONF_EMAIL].strip(),
                CONF_PASSWORD: user_input[CONF_PASSWORD],
            }
            try:
                client = await async_login(self.hass, credentials)
            except ConfigEntryAuthFailed:
                errors["base"] = "invalid_auth"
            except UpdateFailed:
                errors["base"] = "cannot_connect"
            else:
                subscription = str(client.account_data.id_abonnement)
                await self.async_set_unique_id(subscription)
                if reauth:
                    self._abort_if_unique_id_mismatch()
                    return self.async_update_reload_and_abort(
                        self._get_reauth_entry(), data_updates=credentials
                    )
                self._abort_if_unique_id_configured()
                return self.async_create_entry(
                    title=f"{NAME} {subscription}", data=credentials
                )
        return self.async_show_form(
            step_id="reauth_confirm" if reauth else "user",
            data_schema=SCHEMA,
            errors=errors,
        )


class VeoliaOptionsFlow(OptionsFlow):
    """Set the variable and fixed prices for the selected subscription."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Require an explicit price; a missing price is not free water."""
        errors: dict[str, str] = {}
        if user_input is not None:
            for key in (CONF_PRICE_PER_M3, CONF_ANNUAL_FEE):
                if not isfinite(user_input[key]) or user_input[key] < 0:
                    errors[key] = "invalid_price"
            if not errors:
                return self.async_create_entry(
                    title="", data={**self.config_entry.options, **user_input}
                )

        schema = probatio.Schema(
            {
                probatio.Required(CONF_PRICE_PER_M3): NumberSelector(
                    NumberSelectorConfig(
                        mode=NumberSelectorMode.BOX,
                        min=0,
                        step="any",
                        unit_of_measurement="€/m³",
                    )
                ),
                probatio.Required(CONF_ANNUAL_FEE): NumberSelector(
                    NumberSelectorConfig(
                        mode=NumberSelectorMode.BOX,
                        min=0,
                        step=0.01,
                        unit_of_measurement="€/an",
                    )
                ),
            }
        )
        return self.async_show_form(
            step_id="init",
            data_schema=self.add_suggested_values_to_schema(
                schema, {CONF_ANNUAL_FEE: 0.0, **self.config_entry.options}
            ),
            errors=errors,
        )
