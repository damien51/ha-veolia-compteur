"""Set up or reauthenticate a Veolia customer account in the UI."""

from collections.abc import Mapping
from datetime import date
from math import isfinite
from typing import Any

import probatio

from homeassistant.config_entries import (
    SOURCE_REAUTH,
    SOURCE_RECONFIGURE,
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.const import CONF_EMAIL, CONF_PASSWORD
from homeassistant.core import callback
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.selector import (
    BooleanSelector,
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
    CONF_FINANCES,
    CONF_INTERVAL_HOURS,
    CONF_PORTAL,
    CONF_PRICE_PER_M3,
    CONF_TARIFFS,
    DEFAULT_DELAY_LIMIT,
    DEFAULT_INTERVAL_HOURS,
    DEFAULT_PORTAL,
    DOMAIN,
    INTERVAL_HOURS,
    NAME,
)
from .coordinator import ChooseSubscription, async_login, async_lookup_communes
from .models import ALERT_DEFAULTS, tariff_on
from .portals import PORTALS

CREDENTIAL_FIELDS = {
    probatio.Required(CONF_EMAIL): TextSelector(TextSelectorConfig(type=TextSelectorType.EMAIL)),
    probatio.Required(probatio.Secret(CONF_PASSWORD)): str,
}


class VeoliaConfigFlow(ConfigFlow, domain=DOMAIN):
    """Bind the entry to the subscription, not to an e-mail address."""

    VERSION = 3
    _portal = DEFAULT_PORTAL

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        """Configure the local tariff independently of portal credentials."""
        return VeoliaOptionsFlow()

    async def async_step_user(self, user_input=None):
        """Select a portal directly or look it up before entering credentials."""
        return self.async_show_menu(step_id="user", menu_options=["portal", "lookup"])

    async def async_step_lookup(self, user_input=None):
        errors = {}
        if user_input is not None:
            query = user_input.get("query", "").strip()
            if not query:
                return await self.async_step_portal()
            try:
                self._communes = await async_lookup_communes(self.hass, query)
            except ValueError:
                errors["query"] = "invalid_query"
            except UpdateFailed:
                errors["base"] = "lookup_failed"
            else:
                if self._communes:
                    return await self.async_step_commune()
                errors["base"] = "no_commune"
        return self.async_show_form(
            step_id="lookup", errors=errors,
            data_schema=probatio.Schema({probatio.Optional("query"): str}),
        )

    async def async_step_commune(self, user_input=None):
        """Do not guess a municipality from a shared postal code."""
        if user_input is not None and user_input["commune"] in self._communes:
            self._portal = self._communes[user_input["commune"]]
            self._communes = {}
            return await self.async_step_portal()
        return self.async_show_form(
            step_id="commune",
            data_schema=probatio.Schema({
                probatio.Required("commune"): SelectSelector(SelectSelectorConfig(
                    mode=SelectSelectorMode.DROPDOWN, options=list(self._communes)
                ))
            }),
        )

    async def async_step_portal(self, user_input=None):
        return await self._async_credentials(user_input)

    async def async_step_reauth(self, entry_data: Mapping[str, Any]) -> ConfigFlowResult:
        """Ask for credentials again after a confirmed authentication failure."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Use the same checks as on first setup."""
        return await self._async_credentials(user_input)

    async def async_step_reconfigure(self, user_input=None):
        """Change credentials without remapping existing statistics."""
        return await self._async_credentials(user_input)

    async def async_step_subscription(self, user_input=None):
        if user_input is not None and user_input["subscription"] in self._choices:
            credentials, self._credentials = self._credentials, None
            return await self._async_credentials(credentials, user_input["subscription"])
        return self.async_show_form(
            step_id="subscription",
            data_schema=probatio.Schema({
                probatio.Required("subscription"): SelectSelector(SelectSelectorConfig(
                    mode=SelectSelectorMode.LIST, options=list(self._choices)
                ))
            }),
        )

    async def _async_credentials(
        self, user_input: dict[str, Any] | None, selected: str | None = None
    ) -> ConfigFlowResult:
        """Validate credentials and reject duplicate or different subscriptions."""
        errors: dict[str, str] = {}
        reauth = self.source == SOURCE_REAUTH
        reconfigure = self.source == SOURCE_RECONFIGURE
        entry = self._get_reauth_entry() if reauth else (
            self._get_reconfigure_entry() if reconfigure else None
        )
        if entry is not None:
            # Reauthentication must never move a subscription to another backend.
            self._portal = entry.data.get(CONF_PORTAL, DEFAULT_PORTAL)
            try:
                selected = PORTALS[self._portal].subscription(entry.unique_id)
            except (KeyError, TypeError, ValueError):
                return self.async_abort(reason="invalid_portal")
        elif user_input is not None:
            if user_input.get(CONF_PORTAL) not in PORTALS:
                return self.async_abort(reason="invalid_portal")
            self._portal = user_input[CONF_PORTAL]
        portal = PORTALS[self._portal]
        if user_input is not None:
            credentials = {
                CONF_PORTAL: self._portal,
                CONF_EMAIL: user_input[CONF_EMAIL].strip(),
                CONF_PASSWORD: user_input[CONF_PASSWORD],
            }
            try:
                client = await async_login(self.hass, credentials, selected)
            except ChooseSubscription as choice:
                self._credentials = credentials
                self._choices = choice.choices
                return await self.async_step_subscription()
            except ConfigEntryAuthFailed:
                errors["base"] = "invalid_auth"
            except UpdateFailed:
                errors["base"] = "cannot_connect"
            else:
                subscription = str(client.account_data.id_abonnement)
                unique_id = portal.unique_id(subscription)
                await self.async_set_unique_id(unique_id)
                if entry is not None:
                    self._abort_if_unique_id_mismatch()
                    return self.async_update_reload_and_abort(
                        entry, data_updates=credentials,
                        reason="reauth_successful" if reauth else "reconfigure_successful",
                    )
                self._abort_if_unique_id_configured()
                return self.async_create_entry(
                    title=f"{NAME} {unique_id}", data=credentials
                )
        fields = {}
        if entry is None:
            fields[probatio.Required(CONF_PORTAL, default=self._portal)] = SelectSelector(
                SelectSelectorConfig(
                    mode=SelectSelectorMode.DROPDOWN,
                    options=[{"value": host, "label": f"{item.name} ({host})"}
                             for host, item in PORTALS.items()],
                )
            )
        return self.async_show_form(
            step_id="reauth_confirm" if reauth else "reconfigure" if reconfigure else "portal",
            data_schema=probatio.Schema({**fields, **CREDENTIAL_FIELDS}),
            description_placeholders={"portal": portal.name} if entry is not None else None,
            errors=errors,
        )


class VeoliaOptionsFlow(OptionsFlow):
    """Set polling, reading delay and optional prices per subscription."""

    _selected: str | None = None

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        options = self.config_entry.options
        menu = ["settings", "alerts", "finances"]
        if options.get(CONF_PRICE_PER_M3) is not None:
            menu.append("add")
            if options.get(CONF_TARIFFS):
                menu.append("history")
        return self.async_show_menu(step_id="init", menu_options=menu)

    async def async_step_finances(self, user_input=None):
        """Financial data is opt-in for each subscription."""
        options = self.config_entry.options
        if user_input is not None:
            return self.async_create_entry(
                title="", data={**options, CONF_FINANCES: user_input[CONF_FINANCES] is True}
            )
        return self.async_show_form(
            step_id="finances",
            data_schema=probatio.Schema({
                probatio.Required(
                    CONF_FINANCES, default=options.get(CONF_FINANCES, False)
                ): BooleanSelector(),
            }),
        )

    async def async_step_alerts(self, user_input=None):
        errors = {}
        if user_input is not None:
            start, end = user_input.get("away_start"), user_input.get("away_end")
            if bool(start) != bool(end) or (start and (
                start > end or (date.fromisoformat(end) - date.fromisoformat(start)).days > 365
            )):
                errors["base"] = "invalid_away"
            for key in ALERT_DEFAULTS:
                value = user_input[key]
                if not isfinite(value) or value < 0 or (
                    key == "leak_days" and (not 2 <= value <= 14 or int(value) != value)
                ):
                    errors[key] = "invalid_threshold"
            if not errors:
                options = dict(self.config_entry.options)
                for key in ("away_start", "away_end"):
                    options.pop(key, None)
                options.update(user_input)
                return self.async_create_entry(title="", data=options)
        fields = {
            probatio.Required(key): NumberSelector(NumberSelectorConfig(
                mode=NumberSelectorMode.BOX, min=2 if key == "leak_days" else 0,
                step=1 if key == "leak_days" else "any",
            )) for key in ALERT_DEFAULTS
        }
        fields[probatio.Optional("away_start")] = DateSelector()
        fields[probatio.Optional("away_end")] = DateSelector()
        return self.async_show_form(
            step_id="alerts", errors=errors,
            data_schema=self.add_suggested_values_to_schema(
                probatio.Schema(fields), {**ALERT_DEFAULTS, **self.config_entry.options, **(user_input or {})}
            ),
        )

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
