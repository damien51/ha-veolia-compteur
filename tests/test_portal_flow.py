"""Exercise portal selection with stand-ins for the HA forms, not a running Core."""

from datetime import UTC, date, datetime, timedelta
from importlib import import_module
import json
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace
import unittest
from unittest.mock import ANY, AsyncMock, MagicMock, patch
from uuid import uuid4
from zoneinfo import ZoneInfo

from test_api import Response, Session, challenge, login


class FlowHost:
    """Capture step results and unique IDs without loading Home Assistant."""

    def __init_subclass__(cls, domain):
        pass

    source = "user"
    async_show_form = async_show_menu = async_create_entry = async_abort = staticmethod(dict)

    async def async_set_unique_id(self, value):
        self.unique_id = value

    def _abort_if_unique_id_configured(self):
        pass

    def _abort_if_unique_id_mismatch(self):
        assert self.unique_id == self.entry.unique_id

    def async_update_and_abort(self, entry, **kwargs):
        return kwargs

    def async_remove(self):
        pass


class HomeAssistantError(RuntimeError):
    def __init__(self, *, translation_domain, translation_key, translation_placeholders=None):
        self.translation_domain = translation_domain
        self.translation_key = translation_key
        self.translation_placeholders = translation_placeholders
        super().__init__(translation_key)


class UpdateFailed(Exception):
    def __init__(self, message, retry_after=None):
        self.retry_after = retry_after
        super().__init__(message)


class CoordinatorHost:
    """Only HA scheduling is simulated. Run the real Veolia coordinator and API."""

    def __class_getitem__(cls, data):
        return cls

    def __init__(self, hass, logger, **options):
        self.hass = hass
        self.update_interval = options["update_interval"]
        self.last_update_success = True
        self.data = None

    async def async_refresh(self):
        self.data = await self._async_update_data()

    def async_set_updated_data(self, data):
        self.data = data

    def async_update_listeners(self):
        pass


class TimestampCoordinatorHost(CoordinatorHost):
    """Mirror TimestampDataUpdateCoordinator moving last_update_success_time."""

    def async_set_updated_data(self, data):
        self.last_update_success_time = datetime.now(UTC)
        super().async_set_updated_data(data)


class EntityHost:
    def __class_getitem__(cls, coordinator):
        return cls

    def __init__(self, meter):
        self.coordinator = meter

    @property
    def available(self):
        return self.coordinator.last_update_success


package = ModuleType("veolia_flow_test")
package.__path__ = [str(Path(__file__).resolve().parents[1] / "custom_components/veolia_compteur")]
selectors = MagicMock()
selectors.SelectSelectorConfig = dict
selectors.SelectSelector = lambda config: config
class StoreHost:
    """Accept saves without touching the disk."""

    def __init__(self, *args, **kwargs):
        pass

    def __class_getitem__(cls, item):
        return cls

    async def async_save(self, data):
        pass


schemas = SimpleNamespace(Schema=dict, Secret=str, Optional=str,
                          Required=lambda key, default=None: (key, default))
with patch.dict(sys.modules, {
    package.__name__: package,
    "probatio": schemas,
    "homeassistant.config_entries": SimpleNamespace(
        SOURCE_REAUTH="reauth", SOURCE_RECONFIGURE="reconfigure", ConfigEntry=object,
        ConfigFlow=FlowHost, ConfigFlowResult=dict, OptionsFlow=object,
    ),
    "homeassistant.const": SimpleNamespace(
        CONF_EMAIL="email", CONF_PASSWORD="password", PERCENTAGE="%",
        EntityCategory=MagicMock(), UnitOfTime=MagicMock(), UnitOfVolume=MagicMock(),
    ),
    "homeassistant.components.sensor": SimpleNamespace(
        SensorEntity=object, SensorEntityDescription=SimpleNamespace,
        SensorDeviceClass=MagicMock(), SensorStateClass=MagicMock(),
    ),
    "homeassistant.helpers.entity_platform": SimpleNamespace(AddConfigEntryEntitiesCallback=object),
    "homeassistant.helpers.event": SimpleNamespace(async_track_time_change=None),
    "homeassistant.core": SimpleNamespace(callback=lambda func: func, HomeAssistant=object),
    "homeassistant.exceptions": SimpleNamespace(
        ConfigEntryAuthFailed=PermissionError, ConfigEntryError=ValueError, HomeAssistantError=HomeAssistantError,
    ),
    "homeassistant.helpers.aiohttp_client": SimpleNamespace(async_create_clientsession=None),
    "homeassistant.helpers.device_registry": SimpleNamespace(DeviceInfo=dict),
    "homeassistant.helpers.storage": SimpleNamespace(Store=StoreHost),
    "homeassistant.util": SimpleNamespace(dt=MagicMock()),
    "homeassistant.helpers.selector": selectors,
    "homeassistant.helpers.update_coordinator": SimpleNamespace(
        UpdateFailed=UpdateFailed,
        DataUpdateCoordinator=CoordinatorHost,
        TimestampDataUpdateCoordinator=TimestampCoordinatorHost,
        CoordinatorEntity=EntityHost,
    ),
    f"{package.__name__}.statistics": MagicMock(),
}):
    api = import_module(f"{package.__name__}.api")
    coordinator = import_module(f"{package.__name__}.coordinator")
    polling = import_module(f"{package.__name__}.polling")
    flow = import_module(f"{package.__name__}.config_flow")
    package.VeoliaEntry = object
    diagnostics = import_module(f"{package.__name__}.diagnostics")
    sensor = import_module(f"{package.__name__}.sensor")


class PortalFlowTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.flow = flow.VeoliaConfigFlow()
        self.flow.hass = SimpleNamespace(data={}, config_entries=MagicMock())
        self.credentials = {"email": "user@example.invalid", "password": uuid4().hex}
        self.account = SimpleNamespace(account_data=SimpleNamespace(id_abonnement="123"))
        self.login = AsyncMock(return_value=self.account)
        self.lookup = AsyncMock()
        self.enterContext(patch.object(flow, "async_login", self.login))
        self.enterContext(patch.object(flow, "async_lookup_communes", self.lookup))

    async def test_manual_default_and_unknown_portal(self):
        form = await self.flow.async_step_portal()
        options = form["data_schema"]["portal", "eau.veolia.fr"]["options"]
        self.assertEqual(len(options), 14)
        result = await self.flow.async_step_portal(dict(self.credentials, portal="unknown.invalid"))
        self.assertEqual(result["reason"], "invalid_portal")
        self.login.assert_not_awaited()
        self.lookup.assert_not_awaited()

    async def test_lookup_then_multiple_subscriptions(self):
        host = "www.ea-pm.fr"
        self.lookup.return_value = {"Town A": flow.DEFAULT_PORTAL, "Town B": host}
        form = await self.flow.async_step_lookup({"query": "01234"})
        self.assertEqual(form["step_id"], "commune")
        form = await self.flow.async_step_commune({"commune": "Town B"})
        self.assertIn(("portal", host), form["data_schema"])
        self.login.assert_not_awaited()
        async def discover(*args, auth, code):
            auth.expires = flow.monotonic() + 300
            if args[2] is None:
                raise api.ChooseSubscription(["123", "456"])
            return self.account
        self.login.side_effect = discover
        data = dict(self.credentials, portal=host)
        form = await self.flow.async_step_portal(data)
        self.assertEqual(form["step_id"], "subscription")
        result = await self.flow.async_step_subscription({"subscription": "123"})
        self.login.assert_awaited_with(self.flow.hass, data, "123", auth=ANY, code=None)
        self.assertEqual(result["data"], data)
        self.assertEqual(result["options"], {"interval_hours": "24"})
        self.assertEqual(self.flow.unique_id, "pmm_123")
        self.assertIsNone(self.flow._credentials)

    async def test_lookup_failure_never_starts_login(self):
        self.lookup.side_effect = [ValueError(), UpdateFailed("test"), {}]
        for error in ("invalid_query", "lookup_failed", "no_commune"):
            result = await self.flow.async_step_lookup({"query": "Example"})
            self.assertIn(error, result["errors"].values())
        manual = await self.flow.async_step_lookup({})
        self.assertEqual(manual["step_id"], "portal")
        self.login.assert_not_awaited()

    async def test_legacy_reauth_and_regional_reconfiguration_cannot_switch_portals(self):
        for source, stored, uid in [
            ("reauth", {}, "123"),
            ("reconfigure", {"portal": "www.ea-pm.fr"}, "pmm_123"),
        ]:
            with self.subTest(source=source):
                self.flow.source = source
                self.flow.entry = SimpleNamespace(
                    data={**self.credentials, **stored}, unique_id=uid, entry_id="test-id"
                )
                self.flow._get_reauth_entry = self.flow._get_reconfigure_entry = lambda: self.flow.entry
                step = (self.flow.async_step_reauth_confirm if source == "reauth"
                        else self.flow.async_step_reconfigure)
                result = await step(dict(self.credentials, portal="unknown.invalid"))
                expected = dict(self.credentials, portal=stored.get("portal", "eau.veolia.fr"))
                self.login.assert_awaited_with(self.flow.hass, expected, "123", auth=ANY, code=None)
                self.assertEqual(result["data_updates"], expected)
                self.assertEqual(self.flow.unique_id, uid)

    async def test_flow_state_attributes_initialized(self):
        self.assertEqual(self.flow._communes, {})
        self.assertEqual(self.flow._choices, ())
        form = await self.flow.async_step_commune()
        self.assertEqual(form["step_id"], "commune")
        self.flow._auth = api.AuthState(expires=flow.monotonic() + 300)
        form = await self.flow.async_step_subscription()
        self.assertEqual(form["step_id"], "subscription")
        self.assertEqual(form["data_schema"][("subscription", None)]["options"], [])


class SessionTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.hass = SimpleNamespace(data={}, config_entries=MagicMock())
        self.flow = flow.VeoliaConfigFlow()
        self.flow.hass = self.hass
        self.credentials = {"email": "demo@example.invalid", "password": uuid4().hex,
                            "portal": flow.DEFAULT_PORTAL}
        self.entry = SimpleNamespace(
            data=self.credentials, options={}, unique_id="demo", entry_id="test-id",
            title="Demo", async_on_unload=MagicMock(), pref_disable_polling=False,
        )
        self.transport = self.enterContext(patch.object(coordinator, "_session"))

    async def test_shared_previews_reset_on_local_date_options_and_refresh(self):
        self.entry.options = {"price_per_m3": 3}
        meter = self.entry.runtime_data = coordinator.VeoliaCoordinator(self.hass, self.entry)
        now = datetime(2026, 6, 15, 20, tzinfo=UTC)
        coordinator.dt_util.now.return_value = now
        meter.data = SimpleNamespace(
            billing_month=date(2026, 6, 1), daily_volumes={}, reading_date=now.date(),
            forecasts=MagicMock(return_value={"forecast_month": 12}),
        )
        entities = []
        await sensor.async_setup_entry(self.hass, self.entry, entities.extend)
        projections = [e for e in entities if e.entity_description.key.startswith("forecast_")]
        self.assertEqual(len(projections), 8)
        for entity in projections:
            _ = entity.native_value
        meter.data.forecasts.assert_called_once_with(3, 0, None)
        self.assertIs(meter.alerts, meter.alerts)
        first = meter.alerts
        coordinator.dt_util.now.return_value = now + timedelta(days=1)
        self.assertEqual(meter.forecasts["forecast_month"], 12)
        self.assertEqual(meter.data.forecasts.call_count, 2)
        self.entry.options = {"price_per_m3": 5, "away_limit": 40}
        meter.invalidate_calculations()
        self.assertIsNot(first, meter.alerts)
        self.assertEqual(meter.alerts["away_usage"][1]["seuil_l"], 40)
        _ = meter.forecasts
        meter.data.forecasts.assert_called_with(5, 0, None)
        self.assertEqual(meter.data.forecasts.call_count, 3)
        meter._fetch_meter = AsyncMock(return_value=meter.data)
        await meter.async_refresh()
        _ = meter.forecasts
        self.assertEqual(meter.data.forecasts.call_count, 4)

    async def test_auto_price_is_per_meter_and_opt_in_only(self):
        opts = flow.VeoliaOptionsFlow()
        opts.config_entry = self.entry
        opts.async_show_form = opts.async_create_entry = dict
        self.entry.options = {"interval_hours": "6", "price_per_m3": 2}
        form = await opts.async_step_finances()
        self.assertIn(("auto_forecast_price", False), form["data_schema"])
        for enabled, requested, expected in [(True, False, False), (True, True, True),
                                             (False, True, False), (True, False, False)]:
            data = (await opts.async_step_finances({
                "finances": enabled, "auto_forecast_price": requested,
            }))["data"]
            self.assertEqual(data["auto_forecast_price"], expected)
            self.assertEqual(data["interval_hours"], "6")
            self.assertEqual(data["price_per_m3"], 2)
            self.entry.options = data

    async def test_calendar_states_expire_locally_at_midnight_without_losing_daily_reading(self):
        meter = self.entry.runtime_data = coordinator.VeoliaCoordinator(self.hass, self.entry)
        self.entry.options = {"price_per_m3": 4}
        entities = []
        await sensor.async_setup_entry(self.hass, self.entry, entities.extend)
        by_key = {entity.entity_description.key: entity for entity in entities}
        for month in (6, 12):
            now = datetime(2026, month, 30 if month == 6 else 31, 23, 59, tzinfo=UTC)
            coordinator.dt_util.now.return_value = now
            day = now.date()
            meter.data, _ = coordinator.parse_readings(
                [{"date_releve": day.isoformat(), "consommation": {"litre": 500}}],
                [{"annee": 2026, "mois": month, "consommation": {"m3": 0.5}}],
                day, day, contract_start=day,
            )
            self.assertEqual(by_key["yearly"].extra_state_attributes, {
                "mois_reference": day.isoformat()[:7], "mois_manquants": [],
            })
            self.assertEqual(by_key["monthly"].native_value, 0.5)
            self.assertEqual(by_key["monthly_cost"].native_value, 2)
            coordinator.dt_util.now.return_value = now + timedelta(minutes=1)
            for key in ("monthly", "monthly_cost", "monthly_change", "forecast_month", "forecast_month_cost",
                        "yearly", "yearly_cost", "forecast_year", "year_delta"):
                self.assertIsNone(by_key[key].native_value, key)
            self.assertEqual(by_key["daily"].native_value, 500)
            self.assertEqual(by_key["weekly"].native_value, 0.5)
            self.transport.return_value.get.assert_not_called()

    async def test_schedule_is_live_only_and_hidden_when_disabled(self):
        schedule = [{"date": "2026-04-15", "amount": 42.5, "status": "upcoming"}]
        self.entry.options = {"finances": True}
        meter = self.entry.runtime_data = coordinator.VeoliaCoordinator(self.hass, self.entry)
        meter._finance_day = coordinator.dt_util.now.return_value.date()
        meter._finance_summary = {"schedule": schedule}
        entities = []
        await sensor.async_setup_entry(self.hass, self.entry, entities.extend)
        total = next(item for item in entities if item.entity_description.key == "plan_total")
        self.assertIn("schedule", total._unrecorded_attributes)
        self.assertEqual(total.extra_state_attributes, {"schedule": schedule})
        meter.last_update_success = False
        self.assertIsNone(total.extra_state_attributes)
        meter.last_update_success = True
        self.entry.options = {"finances": False}
        self.assertIsNone(total.extra_state_attributes)

    async def test_automatic_price_only_affects_tomorrow_until_next_manual_tariff(self):
        history = {"2025-02-21": {"price_per_m3": 6, "annual_fee": 730}}
        opts = {"finances": True, "price_per_m3": 2, "annual_fee": 365, "tariff_history": history}
        self.entry.options = opts
        meter = coordinator.VeoliaCoordinator(self.hass, self.entry)
        coordinator.dt_util.now.return_value = datetime(2025, 2, 10, 10, tzinfo=UTC)
        start = date(2025, 2, 1)
        meter.data, _ = coordinator.parse_readings(
            [{"date_releve": f"2025-02-{day:02}", "consommation": {"litre": 1000}}
             for day in range(1, 9)],
            [{"annee": 2025, "mois": 2, "consommation": {"m3": 8}}],
            start, date(2025, 2, 10), contract_start=date(2025, 1, 1),
        )
        meter._finances = coordinator.finance.Finances(
            invoices=coordinator.finance.invoices([{
                "code_document": "CFAEAU", "date_emission": "2025-02-04", "montant_facture_ttc": 71,
            }]),
            periods=coordinator.finance.periods([{
                "date_facturation_precedente": "2025-01-01", "date_facturation": "2025-02-01",
                "volume_facture_eau": {"m3": 10},
            }]),
        )
        self.assertIs(meter.forecast_history, history)
        self.entry.options = {**opts, "auto_forecast_price": True}
        meter.invalidate_calculations()
        self.assertFalse(meter.manual_rates_changed())
        self.assertEqual(meter.finance_summary["forecast_price_source"], "estimated_bill")
        # 10 days at 2 (including 2 unpublished days), 10 at 4, 8 at 6, plus 36 fixed.
        forecast = meter.data.forecasts(2, 365, meter.forecast_history)
        self.assertEqual(forecast["forecast_month_cost"], 144)
        self.assertEqual(meter.data.estimated_cost("monthly", 2, 365, history), 24)
        self.assertEqual(list(history), ["2025-02-21"])
        self.entry.runtime_data = meter
        entities = []
        await sensor.async_setup_entry(self.hass, self.entry, entities.extend)
        by_key = {entity.entity_description.key: entity for entity in entities}
        self.assertEqual(len(by_key), len(entities))
        self.assertEqual(by_key["forecast_month_cost"].native_value, 144)
        self.assertEqual(by_key["monthly_cost"].native_value, 24)
        self.assertEqual(by_key["water_price"].native_value, 2)
        self.assertEqual(by_key["price_match"].native_value, "estimated")
        self.assertIsNone(by_key["invoice_price"].native_value)
        self.assertEqual(float(by_key["estimated_invoice_price"].native_value), 7.1)
        self.assertEqual(by_key["estimated_variable_price"].native_value, 4)
        self.assertEqual(float(by_key["billed_price_year"].native_value), 7.1)
        self.assertEqual(by_key["billed_price_year"].extra_state_attributes, {
            "reliability": "estimated", "periods": 1, "estimated_periods": 1,
        })
        self.assertEqual(by_key["billed_price_previous_year"].extra_state_attributes, {
            "reliability": "unavailable", "reason": "no_data",
        })
        self.assertEqual(by_key["billed_price_change"].extra_state_attributes["reason"], "missing_average")
        for key in ("invoiced_year", "billed_year"):
            self.assertEqual(by_key[key].extra_state_attributes["reliability"], "unavailable")
        self.assertEqual(by_key["forecast_price_source"].native_value, "estimated_bill")
        self.assertNotIn("estimated_variable_price", json.dumps(
            await diagnostics.async_get_config_entry_diagnostics(self.hass, self.entry)
        ))
        coordinator.dt_util.now.return_value += timedelta(days=1)
        self.assertEqual(meter.data.forecasts(2, 365, meter.forecast_history)["forecast_month_cost"], 142)
        coordinator.dt_util.now.return_value += timedelta(days=9)
        self.assertEqual(meter.finance_summary["forecast_price_source"], "dated")
        self.assertIs(meter.forecast_history, history)
        self.entry.options = {**opts, "price_per_m3": 3}
        self.assertTrue(meter.manual_rates_changed())
        self.assertIs(meter.forecast_history, history)

    async def test_no_financial_entities_or_derived_rate_without_opt_in(self):
        self.entry.options = {"auto_forecast_price": True, "price_per_m3": 3}
        meter = self.entry.runtime_data = coordinator.VeoliaCoordinator(self.hass, self.entry)
        entities = []
        await sensor.async_setup_entry(self.hass, self.entry, entities.extend)
        self.assertFalse(sensor.FINANCE_KEYS.intersection(e.entity_description.key for e in entities))
        self.assertEqual(meter.finance_summary, {})
        self.assertIsNone(meter.forecast_history)

    async def test_one_sign_in_from_first_form_through_mfa_selection_and_setup(self):
        prompt = challenge(USER_ID_FOR_SRP=uuid4().hex)
        auth, accounts, contract = login()
        auth.body["AuthenticationResult"]["RefreshToken"] = uuid4().hex
        initial = Session(prompt)
        invalid = Session(Response(400, {"__type": "CodeMismatchException"}))
        accepted = Session(auth, accounts)
        selection = Session(accounts, contract)
        runtime = Session(accounts, contract)
        self.transport.side_effect = [initial, invalid, accepted, selection, runtime]
        result = await self.flow.async_step_portal(self.credentials)
        self.assertEqual(result["step_id"], "mfa_code")
        self.assertNotIn(prompt.body["Session"], repr(result))
        result = await self.flow.async_step_mfa_code({"code": "001234"})
        self.assertEqual(result["errors"]["base"], "invalid_code")
        result = await self.flow.async_step_mfa_code({"code": "005678"})
        self.assertEqual(result["step_id"], "subscription")
        result = await self.flow.async_step_subscription({"subscription": "demo"})
        self.assertEqual(result["data"], self.credentials)
        self.assertNotIn("005678", repr(result))
        self.assertIsNone(self.flow._auth)
        self.flow.async_remove()
        meter = coordinator.VeoliaCoordinator(self.hass, self.entry)
        await meter._client.connect("demo")
        self.assertTrue(meter._client.auth.verified)
        self.assertTrue(meter._client.auth.refresh)
        self.assertIsNone(flow.sessions.claim(self.hass, "demo", self.credentials))
        for transport in (initial, invalid, accepted, selection):
            self.assertTrue(transport.detached)
        self.assertEqual([m for m, _, _ in runtime.calls], ["GET", "GET"])
        self.assertEqual([m for m, _, _ in selection.calls], ["GET", "GET"])
        meter._client.clear_credentials()

    async def test_automatic_challenge_stops_polls_and_resumes_same_session(self):
        prompt = challenge()
        start = Session(prompt)
        success = Session(*login())
        self.transport.side_effect = [start, success]
        meter = coordinator.VeoliaCoordinator(self.hass, self.entry)
        self.entry.runtime_data = meter
        with self.assertRaises(PermissionError):
            await meter._async_update_data()
        with self.assertRaises(PermissionError):
            await meter._async_update_data()
        with self.assertRaises(RuntimeError):
            await meter.async_request_refresh()
        self.assertEqual(len(start.calls), 1)
        self.assertFalse(meter._client._password)
        report = await diagnostics.async_get_config_entry_diagnostics(self.hass, self.entry)
        self.assertTrue(report["authentication"]["reauth_required"])
        for field in [self.credentials["email"], self.credentials["password"], prompt.body["Session"]]:
            self.assertNotIn(field, json.dumps(report))
            self.assertNotIn(field, repr(self.hass.data))
        self.flow.source = "reauth"
        self.flow.entry = self.entry
        self.flow._get_reauth_entry = lambda: self.entry
        result = await self.flow.async_step_reauth(self.credentials)
        self.assertEqual(result["step_id"], "mfa_code")
        result = await self.flow.async_step_mfa_code({"code": "002200"})
        self.assertEqual(result["data_updates"], self.credentials)
        self.hass.config_entries.async_schedule_reload.assert_called_once_with("test-id")
        self.assertEqual(success.calls[0][2]["json"]["Session"], prompt.body["Session"])
        self.assertEqual(len(success.calls), 3)

    async def test_cancel_expiry_and_unsupported_challenges(self):
        self.transport.side_effect = [Session(challenge("CUSTOM_CHALLENGE")), Session(challenge())]
        result = await self.flow.async_step_portal(self.credentials)
        self.assertEqual(result["errors"]["base"], "unsupported_verification")
        await self.flow.async_step_portal(self.credentials)
        auth = self.flow._auth
        self.flow.async_remove()
        self.assertIsNone(auth.pending)
        self.assertIsNone(self.flow._credentials)
        self.assertIsNone(self.flow._timeout)
        self.assertFalse(self.hass.data)

    async def test_changed_credentials_cancel_an_already_open_reauth(self):
        start = Session(challenge())
        self.transport.side_effect = [start]
        meter = coordinator.VeoliaCoordinator(self.hass, self.entry)
        with self.assertRaises(PermissionError):
            await meter._async_update_data()
        self.flow.source = "reauth"
        self.flow.entry = self.entry
        self.flow._get_reauth_entry = lambda: self.entry
        await self.flow.async_step_reauth(self.credentials)
        auth = self.flow._auth
        self.entry.data = {**self.credentials, "password": uuid4().hex}
        result = await self.flow.async_step_mfa_code({"code": "001234"})
        self.assertEqual(result["reason"], "already_in_progress")
        self.assertIsNone(auth.pending)
        self.assertIsNone(self.flow._entry_login)
        self.hass.config_entries.async_schedule_reload.assert_not_called()
        self.assertEqual(len(start.calls), 1)

    async def test_mfa_during_optional_finances_stops_further_requests(self):
        self.entry.options = {"finances": True}
        start = Session(*login(), Response(401), challenge("EMAIL_OTP"))
        self.transport.side_effect = [start]
        meter = coordinator.VeoliaCoordinator(self.hass, self.entry)
        coordinator.dt_util.now.return_value = datetime(2026, 6, 18, 8, tzinfo=UTC)
        await meter._client.connect("demo")
        meter._fetch_meter = AsyncMock(return_value=object())
        with self.assertRaises(PermissionError):
            await meter.async_refresh()
        self.assertTrue(meter.auth_report()["reauth_required"])
        self.assertEqual(meter.auth_report()["challenge_type"], "EMAIL_OTP")
        self.assertEqual(len(start.calls), 5)
        self.assertIsNone(meter._client.auth.pending)
        self.assertIsNotNone(flow.sessions.claim(
            self.hass, "demo", self.credentials, reauth_id=self.entry.entry_id
        ).pending)

    async def test_handoff_cannot_cross_accounts_portals_or_subscriptions(self):
        for changed in ({"email": "b@example.invalid"}, {"password": uuid4().hex},
                        {"portal": "www.ea-pm.fr"}):
            auth = api.AuthState(access=uuid4().hex, expires=flow.monotonic() + 3600)
            flow.sessions.offer(self.hass, "demo", self.credentials, auth)
            self.assertIsNone(flow.sessions.claim(self.hass, "other", self.credentials))
            self.assertIsNone(flow.sessions.claim(self.hass, "demo", {**self.credentials, **changed}))
            self.assertFalse(auth.access)
        auth = api.AuthState(access=uuid4().hex, expires=flow.monotonic() + 3600)
        flow.sessions.offer(self.hass, "demo", self.credentials, auth)
        with patch.object(flow.sessions, "monotonic", return_value=flow.monotonic() + 61):
            self.assertIsNone(flow.sessions.claim(self.hass, "demo", self.credentials))
        self.assertFalse(auth.access)

    async def test_poll_caches_and_manual_cooldown(self):
        self.entry.options = {"finances": True, "interval_hours": "3"}
        meter = coordinator.VeoliaCoordinator(self.hass, self.entry)
        now = datetime(2026, 6, 18, 8, tzinfo=UTC)
        coordinator.dt_util.now.return_value = now
        data = SimpleNamespace(reading_date=now.date(), index_date=None, daily_volumes={})
        self.enterContext(patch.object(coordinator, "async_previous", AsyncMock(return_value={
            date(2026, 6, 16): (1, 1),
        })))
        self.enterContext(patch.object(coordinator, "parse_readings", return_value=(data, {})))
        meter._client = SimpleNamespace(
            connect=AsyncMock(), account_data=SimpleNamespace(
                id_abonnement="demo", date_debut_abonnement="2024-01-01"
            ), consumption=AsyncMock(return_value=[]), finance=AsyncMock(return_value=[]),
        )
        reads, finances = meter._client.consumption, meter._client.finance
        await meter.async_refresh()
        self.assertEqual(reads.await_count, 14)
        self.assertEqual(finances.await_count, 3)
        with self.assertRaises(RuntimeError):
            await meter.async_request_refresh()
        reads.reset_mock()
        coordinator.dt_util.now.return_value = now + timedelta(hours=3)
        await meter.async_refresh()
        self.assertEqual(reads.await_count, 2)
        self.assertEqual(finances.await_count, 3)
        meter._manual_after = 0
        await meter.async_request_refresh()
        self.assertEqual(finances.await_count, 6)
        self.assertEqual(reads.await_count, 5)
        reads.reset_mock()
        coordinator.dt_util.now.return_value = now + timedelta(days=1)
        await meter.async_refresh()
        self.assertEqual(reads.await_count, 3)
        self.assertEqual(finances.await_count, 9)
        self.entry.options["finances"] = False
        reads.reset_mock()
        coordinator.dt_util.now.return_value = now + timedelta(days=7)
        await meter.async_refresh()
        self.assertEqual(finances.await_count, 9)
        reads.assert_any_await(2025)
        self.assertEqual(meter.finance_summary, {})
        reads.reset_mock()
        coordinator.dt_util.now.return_value = datetime(2026, 12, 31, 8, tzinfo=UTC)
        await meter.async_refresh()
        reads.assert_any_await(2025)
        reads.reset_mock()
        coordinator.dt_util.now.return_value = datetime(2027, 1, 1, 8, tzinfo=UTC)
        await meter.async_refresh()
        reads.assert_any_await(2026)
        reads.assert_any_await(2027, may_be_missing=True)

    async def test_interval_change_updates_next_sync_without_changing_last_success(self):
        meter = coordinator.VeoliaCoordinator(self.hass, self.entry)
        now = datetime(2026, 10, 24, 9, tzinfo=ZoneInfo("Europe/Paris"))
        coordinator.dt_util.now.return_value = now
        meter.last_update_success_time = now - timedelta(hours=2)
        self.entry.options["interval_hours"] = "24"
        meter.reschedule()
        due = meter.next_sync.astimezone(now.tzinfo)
        self.assertEqual(due.day, 25)
        self.assertTrue(8 <= due.hour < 12)
        self.assertEqual(meter.last_update_success_time, now - timedelta(hours=2))
        self.entry.pref_disable_polling = True
        self.assertIsNone(meter.next_sync)

    async def test_translated_refresh_errors_and_safe_status(self):
        meter = self.entry.runtime_data = coordinator.VeoliaCoordinator(self.hass, self.entry)
        entities = []
        await sensor.async_setup_entry(self.hass, self.entry, entities.extend)
        last = next(s for s in entities if s.entity_description.key == "last_sync")
        meter.async_refresh = AsyncMock()
        meter._polling = True
        with self.assertRaises(HomeAssistantError) as err:
            await meter.async_request_refresh()
        self.assertEqual(err.exception.translation_key, "refresh_busy")
        meter._polling = False
        meter._manual_after = 132
        with patch.object(coordinator, "monotonic", return_value=100.25), self.assertRaises(HomeAssistantError) as err:
            await meter.async_request_refresh()
        self.assertEqual(err.exception.translation_domain, "veolia_compteur")
        self.assertEqual(err.exception.translation_key, "refresh_wait")
        self.assertEqual(err.exception.translation_placeholders, {"seconds": "32"})
        meter.async_refresh.assert_not_called()
        meter._manual_after = 0
        meter.last_update_success = False
        with self.assertRaises(HomeAssistantError) as err:
            await meter.async_request_refresh()
        self.assertEqual(err.exception.translation_key, "refresh_failed")
        self.assertEqual(last.extra_state_attributes, {"sync_status": "failed"})
        meter._blocked = True
        with self.assertRaises(HomeAssistantError) as err:
            await meter.async_request_refresh()
        self.assertEqual(err.exception.translation_key, "refresh_reauth")
        self.assertEqual(last.extra_state_attributes, {"sync_status": "reauth"})
        meter.async_refresh.assert_awaited_once()

    async def test_manual_deadline_is_absolute_stable_and_respects_optional_throttling(self):
        meter = coordinator.VeoliaCoordinator(self.hass, self.entry)
        meter._fetch_meter = AsyncMock(return_value=object())
        now = datetime(2026, 3, 29, 1, 59, tzinfo=ZoneInfo("Europe/Paris"))
        coordinator.dt_util.now.return_value = now
        await meter.async_refresh()
        self.assertEqual(meter.sync_attributes, {
            "sync_status": "ok", "manual_available_at": "2026-03-29T01:04:00+00:00",
        })
        meter.finances_enabled = True
        self.entry.options = {"finances": True}
        meter._client.finance = AsyncMock(side_effect=api.ApiError("sensitive", 1200))
        await meter.async_refresh()
        coordinator.dt_util.now.return_value = now + timedelta(hours=5)
        self.assertEqual(meter.sync_attributes, {
            "sync_status": "ok", "manual_available_at": "2026-03-29T01:19:00+00:00",
        })

    async def test_backoff_blocks_manual_calls_and_settings_do_not_force_requests(self):
        meter = coordinator.VeoliaCoordinator(self.hass, self.entry)
        meter._fetch_meter = AsyncMock(side_effect=UpdateFailed("test", 7200))
        with self.assertRaises(UpdateFailed) as err:
            await meter.async_refresh()
        self.assertGreaterEqual(err.exception.retry_after, 7200)
        meter._manual_after = 0
        with self.assertRaises(RuntimeError):
            await meter.async_request_refresh()
        meter.last_update_success = False
        self.entry.options["interval_hours"] = "24"
        meter.reschedule()
        self.assertFalse(meter.last_update_success)
        meter._fetch_meter.assert_awaited_once()

    async def test_restart_of_setup_does_not_cancel_backoff_or_reset_failure_counter(self):
        first = coordinator.VeoliaCoordinator(self.hass, self.entry)
        first._fetch_meter = AsyncMock(side_effect=UpdateFailed("test", 1200))
        with self.assertRaises(UpdateFailed):
            await first.async_refresh()
        second = coordinator.VeoliaCoordinator(self.hass, self.entry)
        second._fetch_meter = AsyncMock(side_effect=UpdateFailed("test"))
        with self.assertRaises(UpdateFailed) as err:
            await second.async_refresh()
        second._fetch_meter.assert_not_awaited()
        self.assertGreaterEqual(err.exception.retry_after, 1200)
        second._backoff.retry_at = 0
        with self.assertRaises(UpdateFailed) as err:
            await second.async_refresh()
        self.assertGreaterEqual(err.exception.retry_after, 1800)
        self.assertEqual(second.consecutive_failures, 2)
        second._backoff.retry_at = 0
        second._fetch_meter = AsyncMock()
        coordinator.dt_util.now.return_value = datetime(2026, 6, 18, 8, tzinfo=UTC)
        await second.async_refresh()
        self.assertEqual(second.consecutive_failures, 0)
        self.assertIsNone(second._backoff.cleanup)

    async def test_finance_throttle_skips_remaining_reads_but_keeps_meter_data(self):
        self.entry.options = {"finances": True}
        meter = coordinator.VeoliaCoordinator(self.hass, self.entry)
        coordinator.dt_util.now.return_value = datetime(2026, 6, 18, 8, tzinfo=UTC)
        meter._fetch_meter = AsyncMock(return_value=object())
        meter._client.finance = AsyncMock(side_effect=api.ApiError("test", 1800))
        await meter.async_refresh()
        self.assertIs(meter.data, meter._fetch_meter.return_value)
        meter._client.finance.assert_awaited_once_with("invoices")
        meter._manual_after = 0
        with self.assertRaises(RuntimeError):
            await meter.async_request_refresh()
        self.assertGreater(meter._backoff.retry_at, flow.monotonic() + 1700)

    async def test_settings_clear_tariffs_and_edit_guard(self):
        opts = flow.VeoliaOptionsFlow()
        opts.config_entry = self.entry
        opts.async_show_form = opts.async_show_menu = opts.async_create_entry = dict
        self.entry.options = {
            "interval_hours": "6", "delay_limit": 3, "price_per_m3": 2.5, "annual_fee": 120.0,
        }
        result = await opts.async_step_settings({"interval_hours": "6", "delay_limit": 4})
        self.assertNotIn("price_per_m3", result["data"])
        self.assertNotIn("annual_fee", result["data"])
        self.assertEqual(result["data"]["delay_limit"], 4)
        self.entry.options = result["data"]
        self.assertEqual((await opts.async_step_edit())["step_id"], "init")
        self.entry.options = {**result["data"], "price_per_m3": 2.5}
        self.assertEqual((await opts.async_step_edit())["step_id"], "init")
        opts._effective = "not-a-date"
        self.assertEqual((await opts.async_step_edit())["step_id"], "init")

    async def test_alerts_validate_dates_and_cast_leak_days(self):
        opts = flow.VeoliaOptionsFlow()
        opts.config_entry = self.entry
        opts.async_show_form = opts.async_create_entry = dict
        opts.add_suggested_values_to_schema = lambda schema, values: schema
        base = {"high_percent": 50, "leak_percent": 30, "leak_days": 3.0, "away_limit": 20}
        for start, end in (
            ("2026-02-30", "2026-03-01"),
            ("invalid", "2026-03-01"),
            ("2026-03-02", "2026-03-01"),
            ("2025-01-01", "2026-01-02"),
        ):
            with self.subTest(start=start, end=end):
                result = await opts.async_step_alerts({**base, "away_start": start, "away_end": end})
                self.assertEqual(result["errors"]["base"], "invalid_away")
        result = await opts.async_step_alerts({
            **base, "away_start": "2026-03-01", "away_end": "2026-03-05",
        })
        self.assertEqual(result["data"]["leak_days"], 3)
        self.assertIs(type(result["data"]["leak_days"]), int)

    async def test_finance_transient_errors_retry_same_day(self):
        self.entry.options = {"finances": True}
        meter = coordinator.VeoliaCoordinator(self.hass, self.entry)
        now = datetime(2026, 6, 18, 8, tzinfo=UTC)
        coordinator.dt_util.now.return_value = now
        meter._fetch_meter = AsyncMock(return_value=object())

        meter._client.finance = AsyncMock(side_effect=[TimeoutError(), [], []])
        await meter.async_refresh()
        self.assertIsNone(meter._finance_fetch_day)
        meter._client.finance = AsyncMock(return_value=[])
        await meter.async_refresh()
        self.assertEqual(meter._client.finance.await_count, 3)
        self.assertEqual(meter._finance_fetch_day, now.date())

        meter._finance_fetch_day = None
        meter._client.finance = AsyncMock(side_effect=api.ApiError("test", 1800))
        await meter.async_refresh()
        self.assertIsNone(meter._finance_fetch_day)
        meter._backoff.retry_at = 0
        meter._client.finance = AsyncMock(return_value=[])
        await meter.async_refresh()
        self.assertEqual(meter._client.finance.await_count, 3)
        self.assertEqual(meter._finance_fetch_day, now.date())

        meter._finance_fetch_day = None
        meter._client.finance = AsyncMock(side_effect=[[], api.ApiError("test"), []])
        await meter.async_refresh()
        self.assertEqual(meter._client.finance.await_count, 3)
        self.assertIsNone(meter._finance_fetch_day)

    async def test_unreadable_finances_warn_once_without_private_data(self):
        self.entry.options = {"finances": True}
        meter = self.entry.runtime_data = coordinator.VeoliaCoordinator(self.hass, self.entry)
        coordinator.dt_util.now.return_value = datetime(2026, 6, 18, 8, tzinfo=UTC)
        meter._fetch_meter = AsyncMock(return_value=SimpleNamespace(daily_volumes={}))
        good = {"code_document": "CFAEAU", "date_emission": "2025-05-04", "montant_facture_ttc": 71.25}
        bad = {**good, "date_emission": "2026-05-04", "montant_facture_ttc": "private-5432", "cle_document": "secret"}

        no_plan = {"prelevements_echeancier": []}

        async def sync(*results):
            meter._finance_fetch_day = None
            meter._client.finance = AsyncMock(side_effect=results)
            await meter.async_refresh()

        with self.assertLogs(coordinator.__name__, "WARNING") as logs:
            await sync([good, bad], [], no_plan)
        self.assertEqual(len(logs.output), 1)
        self.assertIn("1 facture", logs.output[0])
        for private in ("5432", "71", "2025", "2026", "secret", "demo"):
            self.assertNotIn(private, logs.output[0])
        entities = []
        await sensor.async_setup_entry(self.hass, self.entry, entities.extend)
        by_key = {entity.entity_description.key: entity for entity in entities}
        self.assertIsNone(by_key["invoiced_year"].native_value)
        self.assertEqual(by_key["invoiced_year"].extra_state_attributes["ignored_invoices"], 1)
        self.assertEqual(float(by_key["invoiced_previous_year"].native_value), 71.25)

        with self.assertNoLogs(coordinator.__name__, "WARNING"):
            await sync([good, bad], [], no_plan)
        with self.assertLogs(coordinator.__name__, "WARNING") as logs:
            await sync([good, bad, bad | {"cle_document": "other"}], [{"private": 1}], TimeoutError())
        self.assertEqual(len(logs.output), 3)
        self.assertNotIn("private", str(logs.output))
        with self.assertNoLogs(coordinator.__name__, "WARNING"):
            await sync([good, bad, bad | {"cle_document": "other"}], [{"private": 1}], TimeoutError())
            await sync([good], [], no_plan)
        # A new failure after a recovery is worth a new message.
        with self.assertLogs(coordinator.__name__, "WARNING") as logs:
            await sync([good, bad], [], api.ApiError("private"))
        self.assertEqual(len(logs.output), 2)
        self.assertNotIn("private", str(logs.output))

    async def test_readings_stay_available_during_outage(self):
        meter = self.entry.runtime_data = coordinator.VeoliaCoordinator(self.hass, self.entry)
        entities = []
        await sensor.async_setup_entry(self.hass, self.entry, entities.extend)
        by_key = {entity.entity_description.key: entity for entity in entities}
        meter.data = object()
        meter.last_update_success = False
        self.assertTrue(by_key["reading_delay"].available)
        self.assertTrue(by_key["last_sync"].available)
        self.assertTrue(by_key["water_price"].available)
        self.assertTrue(by_key["daily"].available)
        self.assertFalse(by_key["next_sync"].available)
        meter.data = None
        self.assertFalse(by_key["reading_delay"].available)
        self.assertFalse(by_key["daily"].available)

    def test_schedule_distribution_legacy_preferences_and_dst(self):
        self.assertEqual(polling.interval_hours({}), 6)
        for value in ("1", "3", "6", "12", "24"):
            self.assertEqual(polling.interval_hours({"interval_hours": value}), int(value))
        zone = ZoneInfo("Europe/Paris")
        for month, day in ((3, 28), (10, 24)):
            now = datetime(2026, month, day, 9, tzinfo=zone)
            slots = set()
            for entry_id in ("a", "b", "c"):
                delay = polling.next_delay(now, 24, entry_id)
                due = (now.astimezone(UTC) + delay).astimezone(zone)
                self.assertEqual(due.day, day + 1)
                self.assertTrue(8 <= due.hour < 12)
                slots.add(due.time())
                tomorrow = polling.next_delay(due, 24, entry_id)
                self.assertEqual(tomorrow, timedelta(days=1))
            self.assertEqual(len(slots), 3)
        self.assertGreater(polling.retry_delay(2, None, "a"), polling.retry_delay(1, None, "a"))
        self.assertLess(polling.retry_delay(100, None, "a"), 86500)

    def test_coordinator_detaches_session_on_unload(self):
        meter = coordinator.VeoliaCoordinator(self.hass, self.entry)
        self.assertFalse(self.transport.call_args.kwargs["auto_cleanup"])
        callbacks = [call.args[0] for call in self.entry.async_on_unload.call_args_list]
        self.assertIn(meter._client.clear_credentials, callbacks)
        self.assertIn(meter._client.session.detach, callbacks)

    async def test_clearing_base_price_hides_water_price_but_keeps_history_removable(self):
        self.entry.options = {
            "tariff_history": {"2026-01-01": {"price_per_m3": 4.2, "annual_fee": 100.0}},
        }
        self.entry.runtime_data = coordinator.VeoliaCoordinator(self.hass, self.entry)
        entities = []
        await sensor.async_setup_entry(self.hass, self.entry, entities.extend)
        water_price = next(e for e in entities if e.entity_description.key == "water_price")
        self.assertIsNone(water_price.native_value)

        opts = flow.VeoliaOptionsFlow()
        opts.config_entry = self.entry
        opts.async_show_menu = dict
        self.assertIn("history", (await opts.async_step_init())["menu_options"])
        self.assertEqual((await opts.async_step_manage())["menu_options"], ["remove"])

    async def test_settings_error_preserves_submitted_values(self):
        opts = flow.VeoliaOptionsFlow()
        opts.config_entry = self.entry
        opts.async_show_form = dict
        captured = {}

        def capture(schema, values):
            captured.update(values)
            return schema

        opts.add_suggested_values_to_schema = capture
        submitted = {"interval_hours": "12", "delay_limit": 7, "price_per_m3": -1}
        result = await opts.async_step_settings(submitted)
        self.assertEqual(result["errors"]["price_per_m3"], "invalid_price")
        self.assertEqual(captured["price_per_m3"], -1)
        self.assertEqual(captured["delay_limit"], 7)
        self.assertEqual(captured["interval_hours"], "12")
