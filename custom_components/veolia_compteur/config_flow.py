"""Set up or reauthenticate a Veolia customer account in the UI."""

from collections.abc import Mapping
from datetime import date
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
    DateSelector,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)
from homeassistant.helpers.update_coordinator import UpdateFailed

from .const import (
    CONF_ANNUAL_FEE,
    CONF_DELAY_LIMIT,
    CONF_INTERVAL_HOURS,
    CONF_PRICE_PER_M3,
    CONF_TARIFFS,
    DEFAULT_DELAY_LIMIT,
    DEFAULT_INTERVAL_HOURS,
    DOMAIN,
    INTERVAL_HOURS,
    NAME,
)
from .coordinator import async_login
from .models import tariff_on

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

    VERSION = 3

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
    """Set polling, reading delay and optional prices per subscription."""

    _selected: str | None = None

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        options = self.config_entry.options
        menu = ["settings"]
        if options.get(CONF_PRICE_PER_M3) is not None:
            menu.append("add")
            if options.get(CONF_TARIFFS):
                menu.append("history")
        return self.async_show_menu(step_id="init", menu_options=menu)

    @property
    def _history(self):
        return dict(self.config_entry.options.get(CONF_TARIFFS, {}))

    def _save(self, history):
        return self.async_create_entry(
            title="", data={**self.config_entry.options, CONF_TARIFFS: history}
        )

    async def async_step_history(self, user_input=None):
        history = self._history
        if user_input is not None and user_input["period"] in history:
            self._selected = user_input["period"]
            return await self.async_step_manage()
        choices = [
            {"value": stamp, "label": f"{stamp} · {row[CONF_PRICE_PER_M3]} €/m³ · {row[CONF_ANNUAL_FEE]} €/an"}
            for stamp, row in sorted(history.items(), reverse=True)
        ]
        return self.async_show_form(
            step_id="history",
            data_schema=probatio.Schema({
                probatio.Required("period"): SelectSelector(
                    SelectSelectorConfig(mode=SelectSelectorMode.LIST, options=choices)
                )
            }),
        )

    async def async_step_manage(self, user_input=None):
        return self.async_show_menu(step_id="manage", menu_options=["edit", "remove"])

    async def async_step_remove(self, user_input=None):
        history = self._history
        if self._selected not in history:
            return await self.async_step_init()
        if user_input is not None:
            del history[self._selected]
            return self._save(history)
        return self.async_show_form(
            step_id="remove", data_schema=probatio.Schema({}),
            description_placeholders={"date": self._selected},
        )

    async def async_step_add(self, user_input=None):
        self._selected = None
        errors = {}
        if user_input is not None:
            stamp = user_input["effective"]
            if stamp in self._history:
                errors["effective"] = "duplicate_date"
            else:
                self._effective = stamp
                return await self.async_step_edit()
        return self.async_show_form(
            step_id="add", errors=errors,
            data_schema=probatio.Schema({probatio.Required("effective"): DateSelector()}),
        )

    async def async_step_edit(self, user_input=None):
        history = self._history
        options = self.config_entry.options
        effective = self._selected or self._effective
        price, fee = tariff_on(date.fromisoformat(effective), options[CONF_PRICE_PER_M3],
                               options.get(CONF_ANNUAL_FEE, 0), history)
        errors = {}
        if user_input is not None:
            stamp = user_input["effective"]
            if stamp in history and stamp != self._selected:
                errors["effective"] = "duplicate_date"
            for key in (CONF_PRICE_PER_M3, CONF_ANNUAL_FEE):
                if not isfinite(user_input[key]) or user_input[key] < 0:
                    errors[key] = "invalid_price"
            if not errors:
                history.pop(self._selected, None)
                history[stamp] = {k: user_input[k] for k in (CONF_PRICE_PER_M3, CONF_ANNUAL_FEE)}
                return self._save(history)
        schema = probatio.Schema({
            probatio.Required("effective"): DateSelector(),
            probatio.Required(CONF_PRICE_PER_M3): NumberSelector(NumberSelectorConfig(
                mode=NumberSelectorMode.BOX, min=0, step="any", unit_of_measurement="€/m³"
            )),
            probatio.Required(CONF_ANNUAL_FEE): NumberSelector(NumberSelectorConfig(
                mode=NumberSelectorMode.BOX, min=0, step=0.01, unit_of_measurement="€/an"
            )),
        })
        return self.async_show_form(
            step_id="edit", errors=errors,
            data_schema=self.add_suggested_values_to_schema(schema, user_input or {
                "effective": effective, CONF_PRICE_PER_M3: price, CONF_ANNUAL_FEE: fee
            }),
        )

    async def async_step_settings(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Allow monitoring without a tariff; a missing price is not free water."""
        errors: dict[str, str] = {}
        if user_input is not None:
            for key in (CONF_PRICE_PER_M3, CONF_ANNUAL_FEE):
                if key in user_input and (not isfinite(user_input[key]) or user_input[key] < 0):
                    errors[key] = "invalid_price"
            limit = user_input[CONF_DELAY_LIMIT]
            if not isfinite(limit) or limit < 0 or int(limit) != limit:
                errors[CONF_DELAY_LIMIT] = "invalid_delay"
            if not errors:
                options = {**self.config_entry.options, **user_input}
                options[CONF_DELAY_LIMIT] = int(limit)
                return self.async_create_entry(
                    title="", data=options
                )

        schema = probatio.Schema(
            {
                probatio.Required(CONF_INTERVAL_HOURS): SelectSelector(
                    SelectSelectorConfig(
                        mode=SelectSelectorMode.DROPDOWN,
                        options=[
                            {"value": hours, "label": f"{hours} h"}
                            for hours in INTERVAL_HOURS
                        ],
                    )
                ),
                probatio.Required(CONF_DELAY_LIMIT): NumberSelector(
                    NumberSelectorConfig(mode=NumberSelectorMode.BOX, min=0, step=1)
                ),
                probatio.Optional(CONF_PRICE_PER_M3): NumberSelector(
                    NumberSelectorConfig(
                        mode=NumberSelectorMode.BOX,
                        min=0,
                        step="any",
                        unit_of_measurement="€/m³",
                    )
                ),
                probatio.Optional(CONF_ANNUAL_FEE): NumberSelector(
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
            step_id="settings",
            data_schema=self.add_suggested_values_to_schema(
                schema,
                {
                    CONF_INTERVAL_HOURS: DEFAULT_INTERVAL_HOURS,
                    CONF_DELAY_LIMIT: DEFAULT_DELAY_LIMIT,
                    CONF_ANNUAL_FEE: 0.0,
                    **self.config_entry.options,
                },
            ),
            errors=errors,
        )
