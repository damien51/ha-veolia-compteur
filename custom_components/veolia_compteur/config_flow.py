"""Set up or reauthenticate a Veolia customer account in the UI."""

import asyncio
from collections.abc import Mapping
from datetime import date
from math import isfinite
from time import monotonic
from types import MappingProxyType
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

from . import sessions
from .api import (
    ApiError, AuthState, ChooseSubscription, CodeExpired, CodeRejected, InvalidCredentials,
    VerificationRequired,
)
from .const import (
    CONF_ANNUAL_FEE,
    CONF_AUTO_PRICE,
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
    LEGACY_INTERVAL_HOURS,
    NAME,
)
from .coordinator import async_login, async_lookup_communes
from .models import ALERT_DEFAULTS, tariff_on
from .portals import PORTALS

CREDENTIAL_FIELDS = {
    probatio.Required(CONF_EMAIL): TextSelector(TextSelectorConfig(type=TextSelectorType.EMAIL)),
    probatio.Required(probatio.Secret(CONF_PASSWORD)): TextSelector(
        TextSelectorConfig(type=TextSelectorType.PASSWORD)
    ),
}


class VeoliaConfigFlow(ConfigFlow, domain=DOMAIN):
    """Bind the entry to the subscription, not to an e-mail address."""

    VERSION = 3
    _portal = DEFAULT_PORTAL
    _credentials = None
    _selected = None
    _auth: AuthState | None = None
    _entry_login = None
    _timeout: asyncio.TimerHandle | None = None
    _retry_at = 0.0
    _busy = False
    _removed = False
    _communes: Mapping[str, str] = MappingProxyType({})
    _choices: tuple[str, ...] = ()

    @callback
    def _forget(self):
        if self._timeout:
            self._timeout.cancel()
            self._timeout = None
        if self._auth:
            self._auth.clear()
            self._auth = None
        self._credentials = self._selected = None
        self._entry_login = None
        self._choices = ()

    @callback
    def async_remove(self):
        """Also called when the user closes the dialog."""
        self._removed = True
        self._forget()
        super().async_remove()

    def _hold(self, credentials, auth):
        self._credentials, self._auth = credentials, auth
        deadline = auth.pending.expires if auth.pending else min(auth.expires, monotonic() + 900)
        if self._timeout:
            self._timeout.cancel()
        self._timeout = asyncio.get_running_loop().call_later(
            max(0, deadline - monotonic()), self._forget
        )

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
        """Resume a pending verification without triggering a second code."""
        entry = self._get_reauth_entry()
        auth = sessions.claim(
            self.hass, entry.unique_id, entry.data, reauth_id=entry.entry_id
        )
        if auth is not None:
            self._portal = entry.data.get(CONF_PORTAL, DEFAULT_PORTAL)
            self._entry_login = entry.data
            self._hold(entry.data, auth)
            return await self.async_step_mfa_code()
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
        if self._auth is None or self._auth.expires <= monotonic():
            return await self._async_credentials(None, error="expired")
        if user_input is not None and user_input["subscription"] in self._choices:
            return await self._async_credentials(self._credentials, user_input["subscription"])
        return self.async_show_form(
            step_id="subscription",
            data_schema=probatio.Schema({
                probatio.Required("subscription"): SelectSelector(SelectSelectorConfig(
                    mode=SelectSelectorMode.LIST, options=list(self._choices)
                ))
            }),
        )

    async def async_step_mfa_code(self, user_input=None):
        if (not self._auth or not self._auth.pending
                or monotonic() >= self._auth.pending.expires):
            return await self._async_credentials(None, error="expired")
        if user_input is not None:
            return await self._async_credentials(
                self._credentials, self._selected, code=user_input["code"].strip()
            )
        return self._code_form()

    def _code_form(self, error=None):
        return self.async_show_form(
            step_id="mfa_code",
            data_schema=probatio.Schema({probatio.Required(probatio.Secret("code")): str}),
            description_placeholders={"portal": PORTALS[self._portal].name},
            errors={"base": error} if error else {},
        )

    async def _async_credentials(
        self, user_input: Mapping[str, Any] | None, selected: str | None = None,
        *, code: str | None = None, error: str | None = None,
    ) -> ConfigFlowResult:
        """Validate credentials and reject duplicate or different subscriptions."""
        if self._busy or self._removed:
            return self.async_abort(reason="already_in_progress")
        errors = {"base": error} if error else {}
        if error:
            self._forget()
        reauth = self.source == SOURCE_REAUTH
        reconfigure = self.source == SOURCE_RECONFIGURE
        entry = self._get_reauth_entry() if reauth else (
            self._get_reconfigure_entry() if reconfigure else None
        )
        if entry is not None:
            # Reauthentication must never move a subscription to another backend.
            if self._entry_login is not None and not sessions.same_login(self._entry_login, entry.data):
                self._forget()
                return self.async_abort(reason="already_in_progress")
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
        if user_input is not None and monotonic() < self._retry_at:
            errors["base"] = "rate_limited"
            user_input = None
        if user_input is not None:
            credentials = {
                CONF_PORTAL: self._portal,
                CONF_EMAIL: user_input[CONF_EMAIL].strip(),
                CONF_PASSWORD: user_input[CONF_PASSWORD],
            }
            if self._auth and (
                user_input is not self._credentials
                or not sessions.same_login(self._credentials, credentials)
            ):
                return await self._async_credentials(None, error="expired")
            self._busy = True
            if entry is not None:
                self._entry_login = entry.data
            auth = self._auth or AuthState()
            self._auth = auth
            if self._timeout:
                self._timeout.cancel()
                self._timeout = None
            try:
                client = await async_login(self.hass, credentials, selected, auth=auth, code=code)
            except VerificationRequired:
                if auth.pending and not self._removed:
                    self._selected = selected
                    self._hold(credentials, auth)
                    return self._code_form()
                errors["base"] = "unsupported_verification"
            except CodeRejected:
                if auth.pending and not self._removed:
                    self._hold(credentials, auth)
                    return self._code_form("invalid_code")
                errors["base"] = "expired"
            except CodeExpired:
                errors["base"] = "expired"
            except ChooseSubscription as choice:
                self._hold(credentials, auth)
                self._choices = choice.choices
                return await self.async_step_subscription()
            except InvalidCredentials:
                errors["base"] = "invalid_auth"
            except ApiError as exc:
                if exc.retry_after:
                    self._retry_at = monotonic() + exc.retry_after
                errors["base"] = "rate_limited" if exc.retry_after else "cannot_connect"
            else:
                unique_id = portal.unique_id(str(client.account_data.id_abonnement))
                return await self._finish_login(entry, unique_id, credentials, auth)
            finally:
                self._busy = False
                if self._removed:
                    auth.clear()
                if self._removed or not self._timeout:
                    self._forget()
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

    async def _finish_login(self, entry, unique_id, credentials, auth):
        """Only transfer a verified session once the entry identity is settled."""
        await self.async_set_unique_id(unique_id)
        if entry is not None:
            self._abort_if_unique_id_mismatch()
            if self._entry_login is None or not sessions.same_login(self._entry_login, entry.data):
                return self.async_abort(reason="already_in_progress")
        else:
            self._abort_if_unique_id_configured()
        if self._removed:
            return self.async_abort(reason="already_in_progress")
        if entry is not None:
            result = self.async_update_and_abort(
                entry, data_updates=credentials,
                reason="reauth_successful" if self.source == SOURCE_REAUTH else "reconfigure_successful",
            )
        else:
            result = self.async_create_entry(
                title=f"{NAME} {unique_id}", data=credentials,
                options={CONF_INTERVAL_HOURS: DEFAULT_INTERVAL_HOURS},
            )
        sessions.offer(self.hass, unique_id, credentials, auth)
        self._auth = None
        if entry is not None:
            # The password can be unchanged after MFA. Always reload exactly this
            # entry, after its one-shot session is available for the first poll.
            self.hass.config_entries.async_schedule_reload(entry.entry_id)
        return result


class VeoliaOptionsFlow(OptionsFlow):
    """Set polling, reading delay and optional prices per subscription."""

    _selected: str | None = None
    _effective: str | None = None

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
            enabled = user_input[CONF_FINANCES] is True
            return self.async_create_entry(
                title="", data={
                    **options, CONF_FINANCES: enabled,
                    CONF_AUTO_PRICE: enabled and user_input.get(CONF_AUTO_PRICE) is True,
                },
            )
        return self.async_show_form(
            step_id="finances",
            data_schema=probatio.Schema({
                probatio.Required(
                    CONF_FINANCES, default=options.get(CONF_FINANCES, False)
                ): BooleanSelector(),
                probatio.Required(
                    CONF_AUTO_PRICE, default=options.get(CONF_AUTO_PRICE, False)
                ): BooleanSelector(),
            }),
        )

    async def async_step_alerts(self, user_input=None):
        errors = {}
        if user_input is not None:
            start, end = user_input.get("away_start"), user_input.get("away_end")
            if bool(start) != bool(end):
                errors["base"] = "invalid_away"
            elif start:
                try:
                    span = (date.fromisoformat(end) - date.fromisoformat(start)).days
                except (TypeError, ValueError):
                    errors["base"] = "invalid_away"
                else:
                    if span < 0 or span > 365:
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
                options["leak_days"] = int(user_input["leak_days"])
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
        actions = (
            ["edit", "remove"]
            if self.config_entry.options.get(CONF_PRICE_PER_M3) is not None
            else ["remove"]
        )
        return self.async_show_menu(step_id="manage", menu_options=actions)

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
        base_price = options.get(CONF_PRICE_PER_M3)
        if effective is None or base_price is None:
            return await self.async_step_init()
        try:
            effective_date = date.fromisoformat(effective)
        except (TypeError, ValueError):
            return await self.async_step_init()
        price, fee = tariff_on(effective_date, base_price,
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
                options = dict(self.config_entry.options)
                for key in (CONF_PRICE_PER_M3, CONF_ANNUAL_FEE):
                    options.pop(key, None)
                options.update(user_input)
                options[CONF_DELAY_LIMIT] = int(limit)
                return self.async_create_entry(
                    title="", data=options
                )

        intervals = INTERVAL_HOURS
        if str(self.config_entry.options.get(CONF_INTERVAL_HOURS)) == "1":
            intervals = ("1", *intervals)
        schema = probatio.Schema(
            {
                probatio.Required(CONF_INTERVAL_HOURS): SelectSelector(
                    SelectSelectorConfig(
                        mode=SelectSelectorMode.DROPDOWN,
                        options=[
                            {"value": hours, "label": f"{hours} h"}
                            for hours in intervals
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
                    CONF_INTERVAL_HOURS: LEGACY_INTERVAL_HOURS,
                    CONF_DELAY_LIMIT: DEFAULT_DELAY_LIMIT,
                    CONF_ANNUAL_FEE: 0.0,
                    **self.config_entry.options,
                    **(user_input or {}),
                },
            ),
            errors=errors,
        )
