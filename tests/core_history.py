"""Write simulated Veolia readings to a real Home Assistant and read back its history.

Run separately from the stubbed unit tests, with Home Assistant installed. Only the
HTTP transport and the current date are simulated: the config flow, the coordinator,
Recorder and its SQLite database are the real ones.
"""

import asyncio
from datetime import UTC, date, datetime, timedelta
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
from unittest import IsolatedAsyncioTestCase, main
from unittest.mock import patch
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

from homeassistant import bootstrap, loader
from homeassistant.components.recorder import get_instance
from homeassistant.components.recorder.tasks import RecorderTask
from homeassistant.components.recorder.statistics import async_add_external_statistics, statistics_during_period
from homeassistant.config_entries import SOURCE_USER, ConfigEntry, ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util

from custom_components.veolia_compteur.api import COGNITO_URL
from custom_components.veolia_compteur.const import DOMAIN, VEOLIA_URL
from custom_components.veolia_compteur.sensor import OPTIONAL_KEYS
from custom_components.veolia_compteur.statistics import _cost_metadata, _volume_metadata

PARIS = ZoneInfo("Europe/Paris")
CREDENTIALS = {"portal": "eau.veolia.fr", "email": "example@example.invalid", "password": "not-a-real-password"}
WATER = f"{DOMAIN}:eau_90001"
COST = f"{DOMAIN}:cout_90001"


def days(start, end):
    return [start + timedelta(days=n) for n in range((end - start).days + 1)]


class Response:
    def __init__(self, status, body=None):
        self.hold = None
        self.status = status
        self.headers = {}
        self.content = self
        self._body = json.dumps(body).encode()

    async def __aenter__(self):
        if self.hold is not None:
            await self.hold.wait()
        return self

    async def __aexit__(self, *args):
        pass

    async def iter_chunked(self, size):
        yield self._body


class Veolia:
    """The provider's side: one contract whose published readings the tests edit."""

    def __init__(self, contract_start):
        self.contract_start = contract_start
        self.litres = {}
        self.down = False
        self.refuses_login = False
        self.hold = None  # An asyncio.Event: answer no reading before it is set.
        self.gets = 0
        self.totals_status = {}  # HTTP status by year, instead of the yearly totals.

    def post(self, url, **kwargs):
        assert url == COGNITO_URL
        if self.refuses_login:
            return Response(400, {"__type": "NotAuthorizedException", "message": "Incorrect username or password."})
        return Response(200, {"AuthenticationResult": {"AccessToken": "simulated", "ExpiresIn": 3600}})

    def get(self, url, **kwargs):
        self.gets += 1
        response = self._answer(url, **kwargs)
        response.hold = self.hold
        return response

    def _answer(self, url, *, params=None, **kwargs):
        assert url.startswith(VEOLIA_URL + "/")
        path = urlsplit(url).path.lstrip("/")
        if self.down:
            return Response(503)
        if path == "espace-client":
            contract = {"id_abonnement": "90001", "numero_compteur": "METER"}
            return Response(200, {"contacts": [{"id_contact": 1, "tiers": [{"id": 2, "abonnements": [contract]}]}]})
        if path == "abonnements/90001/facturation":
            return Response(200, {"numero_pds": "PDS", "date_debut_abonnement": self.contract_start.isoformat()})
        year = int(params["annee"]) if params else None
        if path == "consommations/90001/journalieres":
            month = int(params["mois"])
            return Response(200, [
                {"date_releve": day.isoformat(), "consommation": {"litre": value}}
                for day, value in self.litres.items() if (day.year, day.month) == (year, month)
            ])
        if path in ("documents-archive/abonnement/90001/factures", "consommations/facturation/90001"):
            return Response(204)
        if path == "abonnements/90001/facturation/mensualisation/plan":
            return Response(204)
        assert path == "consommations/90001/mensuelles", path
        if year in self.totals_status:
            return Response(self.totals_status[year])
        totals = {}
        for day, value in self.litres.items():
            if day.year == year:
                totals[day.month] = totals.get(day.month, 0) + value
        return Response(200, [
            {"annee": year, "mois": month, "consommation": {"m3": total / 1000}} for month, total in totals.items()
        ])

    def detach(self):
        pass


class PausedRecorder(RecorderTask):
    """Hold the write queue, as a busy database would."""

    def __init__(self):
        self.resume = Event()

    def run(self, instance):
        self.resume.wait(30)


class RealHome(IsolatedAsyncioTestCase):
    """A real Home Assistant with one simulated meter, shared with core_blueprints.py."""

    extra_config = {}

    async def asyncSetUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.config_dir = directory.name
        self.hass = None
        self.today = date(2026, 3, 20)
        self.veolia = Veolia(date(2026, 3, 1))
        zone = dt_util.get_default_time_zone()
        self.addCleanup(dt_util.set_default_time_zone, zone)
        for target, replacement in (
            ("homeassistant.util.dt.now", self._now),
            ("custom_components.veolia_compteur.coordinator.async_create_clientsession",
             lambda *args, **kwargs: self.veolia),
        ):
            patcher = patch(target, replacement)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.addAsyncCleanup(self._stop)
        await self._start()

    def _now(self, time_zone=None):
        noon = datetime(self.today.year, self.today.month, self.today.day, 12, tzinfo=PARIS)
        return noon.astimezone(time_zone or PARIS)

    async def _start(self):
        """Boot on the same directory, so a second call is a genuine restart."""
        self.hass = hass = HomeAssistant(self.config_dir)
        hass.config.skip_pip = True
        loader.async_setup(hass)
        config = {
            "homeassistant": {"time_zone": "Europe/Paris"},
            "recorder": {
                "db_url": f"sqlite:///{Path(self.config_dir) / 'history.db'}", "commit_interval": 0,
            },
            **self.extra_config,
        }
        self.assertIsNotNone(await bootstrap.async_from_config_dict(config, hass))
        self.assertIn("recorder", hass.config.components)
        await self._before_started()
        await hass.async_start()
        await self._settle()

    async def _stop(self):
        if self.hass is not None:
            await self.hass.async_stop(force=True)
            self.hass = None

    async def _restart(self):
        await self._stop()
        await self._start()

    async def _restart_while_veolia_is_slow(self):
        """Home Assistant finishes starting although Veolia has not answered yet."""
        self.veolia.hold = asyncio.Event()
        await self._stop()
        with patch.object(self, "_settle", self._settle_without_sync):
            async with asyncio.timeout(20):
                await self._start()
        self.assertIs(self.entry.state, ConfigEntryState.LOADED)
        self.assertIs(self.entry.runtime_data.first_sync_pending, True)

    async def _settle_without_sync(self):
        await self.hass.async_block_till_done()

    async def _before_started(self):
        """Hook between the setup of every integration and the "started" event."""

    async def _settle(self):
        # Saved readings are shown first: also wait for the sync that follows in the background.
        await self.hass.async_block_till_done(wait_background_tasks=True)
        await self.hass.async_add_executor_job(get_instance(self.hass).block_till_done)
        await self.hass.async_block_till_done()

    @property
    def entry(self):
        entry, = self.hass.config_entries.async_entries(DOMAIN)
        return entry

    async def _add_meter(self):
        """Go through the same forms as a user."""
        flow = self.hass.config_entries.flow
        result = await flow.async_init(DOMAIN, context={"source": SOURCE_USER})
        result = await flow.async_configure(result["flow_id"], {"next_step_id": "portal"})
        result = await flow.async_configure(result["flow_id"], CREDENTIALS)
        self.assertIs(result["type"], FlowResultType.CREATE_ENTRY)
        await self._settle()
        self.assertIs(self.entry.state, ConfigEntryState.LOADED)

    async def _set_price(self, price, fee, *, settle=True):
        flow = self.hass.config_entries.options
        result = await flow.async_init(self.entry.entry_id)
        result = await flow.async_configure(result["flow_id"], {"next_step_id": "settings"})
        result = await flow.async_configure(result["flow_id"], {
            "interval_hours": "24", "delay_limit": 4, "price_per_m3": price, "annual_fee": fee,
        })
        self.assertIs(result["type"], FlowResultType.CREATE_ENTRY)
        await (self._settle() if settle else self.hass.async_block_till_done())

    async def _add_tariff(self, effective, price, fee):
        flow = self.hass.config_entries.options
        result = await flow.async_init(self.entry.entry_id)
        result = await flow.async_configure(result["flow_id"], {"next_step_id": "add"})
        result = await flow.async_configure(result["flow_id"], {"effective": effective.isoformat()})
        result = await flow.async_configure(result["flow_id"], {
            "effective": effective.isoformat(), "price_per_m3": price, "annual_fee": fee,
        })
        self.assertIs(result["type"], FlowResultType.CREATE_ENTRY)
        await self._settle()

    async def _sync(self, today=None, *, success=True):
        """The same call as the daily timer."""
        if today is not None:
            self.today = today
        await self.entry.runtime_data.async_refresh()
        await self._settle()
        self.assertIs(self.entry.runtime_data.last_update_success, success)

    async def _read(self, source, period):
        """The query behind the Energy dashboard, in the stored unit."""
        result = await get_instance(self.hass).async_add_executor_job(
            statistics_during_period, self.hass, dt_util.utc_from_timestamp(0), None,
            {source}, period, None, {"state", "sum", "change"},
        )
        return result.get(source, [])

    async def _assert_history(self, source, expected):
        """One row per local day, at midnight, with a running total and no reset."""
        rows = await self._read(source, "hour")
        starts = [datetime.fromtimestamp(row["start"], PARIS) for row in rows]
        self.assertEqual([start.date() for start in starts], sorted(expected))
        self.assertEqual({(start.hour, start.minute) for start in starts}, {(0, 0)})
        total = 0
        for day, row in zip(sorted(expected), rows, strict=True):
            total += expected[day]
            for key, value in (("state", expected[day]), ("sum", total), ("change", expected[day])):
                self.assertAlmostEqual(row[key], value, places=5, msg=f"{day} {key}")
        # The dashboard groups by local day: no value may slip to a neighbouring one.
        grouped = {
            datetime.fromtimestamp(row["start"], PARIS).date(): row["change"]
            for row in await self._read(source, "day")
        }
        self.assertEqual(grouped.keys(), expected.keys())
        for day, value in expected.items():
            self.assertAlmostEqual(grouped[day], value, places=5, msg=f"{day} grouped")

    def _publish(self, start, end):
        """Distinct volumes, so that a swapped or shifted day cannot go unnoticed."""
        for day in days(start, end):
            self.veolia.litres[day] = 100 + day.toordinal() % 97

    def _costs(self, price, fee, end=None):
        """2026 has 365 days; days without a reading only bear the subscription."""
        litres = self.veolia.litres
        return {
            day: litres.get(day, 0) * price / 1000 + fee / 365
            for day in days(self.veolia.contract_start, end or max(litres))
        }


class CoreHistory(RealHome):
    async def test_first_import_then_new_days(self):
        self._publish(date(2026, 3, 1), date(2026, 3, 18))
        self.veolia.litres[date(2026, 3, 7)] = 0  # A genuine zero is a reading.
        await self._add_meter()
        await self._assert_history(WATER, self.veolia.litres)
        self.assertEqual(await self._read(COST, "hour"), [])

        await self._sync()  # Nothing new: nothing may be counted twice.
        await self._assert_history(WATER, self.veolia.litres)

        self._publish(date(2026, 3, 19), date(2026, 3, 20))
        await self._sync(date(2026, 3, 21))
        await self._assert_history(WATER, self.veolia.litres)

    async def test_corrected_reading_moves_later_totals(self):
        self._publish(date(2026, 3, 1), date(2026, 3, 18))
        await self._add_meter()
        await self._set_price(4, 365)
        self.veolia.litres[date(2026, 3, 5)] += 250
        self.veolia.litres[date(2026, 3, 12)] = 0
        await self._sync(date(2026, 3, 21))
        await self._assert_history(WATER, self.veolia.litres)
        await self._assert_history(COST, self._costs(4, 365))

    async def test_correction_in_previous_month(self):
        self._publish(date(2026, 3, 1), date(2026, 4, 2))
        self.today = date(2026, 4, 3)
        await self._add_meter()
        self.veolia.litres[date(2026, 3, 10)] += 80
        await self._sync(date(2026, 4, 4))
        await self._assert_history(WATER, self.veolia.litres)

    async def test_late_reading_fills_its_own_day(self):
        self._publish(date(2026, 3, 1), date(2026, 3, 18))
        late = self.veolia.litres.pop(date(2026, 3, 9))
        await self._add_meter()
        await self._set_price(4, 365)
        await self._assert_history(WATER, self.veolia.litres)
        await self._assert_history(COST, self._costs(4, 365))

        self.veolia.litres[date(2026, 3, 9)] = late
        await self._sync(date(2026, 3, 21))
        await self._assert_history(WATER, self.veolia.litres)
        await self._assert_history(COST, self._costs(4, 365))

    async def test_day_withdrawn_by_the_portal_is_kept(self):
        self._publish(date(2026, 3, 1), date(2026, 3, 18))
        await self._add_meter()
        complete = dict(self.veolia.litres)
        del self.veolia.litres[date(2026, 3, 9)]
        await self._sync(date(2026, 3, 21))
        await self._assert_history(WATER, complete)

    async def test_daylight_saving_changes(self):
        for start, end in ((date(2026, 3, 25), date(2026, 4, 2)), (date(2026, 10, 20), date(2026, 10, 30))):
            with self.subTest(start=start):
                self.veolia.contract_start = start
                self.veolia.litres.clear()
                self._publish(start, end)
                self.today = end + timedelta(days=1)
                await self._add_meter()
                await self._set_price(4, 365)
                self.veolia.litres[start] += 40
                await self._sync(end + timedelta(days=2))
                await self._assert_history(WATER, self.veolia.litres)
                await self._assert_history(COST, self._costs(4, 365))
            await self.hass.config_entries.async_remove(self.entry.entry_id)
            get_instance(self.hass).async_clear_statistics([WATER, COST])
            await self._settle()

    async def test_price_changes_reprice_without_double_counting(self):
        self._publish(date(2026, 3, 1), date(2026, 3, 18))
        await self._add_meter()
        await self._set_price(4, 365)
        await self._assert_history(COST, self._costs(4, 365))
        await self._set_price(5, 730)
        await self._assert_history(COST, self._costs(5, 730))

        change = date(2026, 3, 11)
        await self._add_tariff(change, 6, 365)
        expected = {
            day: value if day < change else self._costs(6, 365)[day]
            for day, value in self._costs(5, 730).items()
        }
        await self._assert_history(COST, expected)
        await self._assert_history(WATER, self.veolia.litres)

    async def test_price_restored_before_recorder_writes_the_first_change(self):
        self.veolia.contract_start = date(2026, 2, 1)
        self._publish(date(2026, 2, 1), date(2026, 3, 18))
        await self._add_meter()
        await self._set_price(4, 365)
        for prices in ((5, 4), (5, 6, 4), (5, 4, 5)):
            with self.subTest(prices=prices):
                pause = PausedRecorder()
                self.addCleanup(pause.resume.set)
                get_instance(self.hass).queue_task(pause)
                for price in prices:
                    await self._set_price(price, 365, settle=False)
                pause.resume.set()
                await self._settle()
                await self._assert_history(COST, self._costs(prices[-1], 365))
                await self._assert_history(WATER, self.veolia.litres)

    async def test_outage_then_restart_catches_up(self):
        self._publish(date(2026, 3, 1), date(2026, 3, 18))
        await self._add_meter()
        await self._set_price(4, 365)
        before = dict(self.veolia.litres)
        self._publish(date(2026, 3, 19), date(2026, 3, 27))
        self.veolia.litres[date(2026, 3, 18)] += 30  # Partial last day, completed later.

        self.veolia.down = True
        with self.assertLogs("custom_components.veolia_compteur.coordinator", "ERROR"):
            await self._sync(date(2026, 3, 25), success=False)
        await self._assert_history(WATER, before)

        self.veolia.down = False
        self.today = date(2026, 3, 28)
        await self._restart()
        self.assertIs(self.entry.state, ConfigEntryState.LOADED)
        await self._assert_history(WATER, self.veolia.litres)
        await self._assert_history(COST, self._costs(4, 365))

    def _states(self):
        """Every enabled entity of the meter, by its stable key."""
        registry = er.async_get(self.hass)
        return {
            item.unique_id.removeprefix("90001_"): self.hass.states.get(item.entity_id)
            for item in er.async_entries_for_config_entry(registry, self.entry.entry_id) if not item.disabled
        }

    async def _enable_all(self):
        """Also cover the entities a new meter leaves disabled."""
        registry = er.async_get(self.hass)
        for item in er.async_entries_for_config_entry(registry, self.entry.entry_id):
            registry.async_update_entity(item.entity_id, disabled_by=None)
        await self.hass.config_entries.async_reload(self.entry.entry_id)
        await self._settle()

    async def test_new_meter_leaves_optional_sensors_disabled(self):
        self._publish(date(2026, 3, 1), date(2026, 3, 18))
        registry = er.async_get(self.hass)
        # As registered by an earlier version: updating must not disable it.
        existing = registry.async_get_or_create("sensor", DOMAIN, "90001_previous_day")
        await self._add_meter()
        disabled = {
            item.unique_id.removeprefix("90001_"): item.disabled_by
            for item in er.async_entries_for_config_entry(registry, self.entry.entry_id) if item.disabled
        }
        self.assertEqual(disabled, dict.fromkeys(
            OPTIONAL_KEYS - {"previous_day"}, er.RegistryEntryDisabler.INTEGRATION
        ))
        self.assertEqual(len(OPTIONAL_KEYS), 13)
        self.assertIsNotNone(self.hass.states.get(existing.entity_id))
        self.assertEqual(len(self._states()), 55 - 12)

    @property
    def _saved(self):
        return Path(self.config_dir) / ".storage" / f"{DOMAIN}.{self.entry.entry_id}"

    async def _restart_during_outage(self, today):
        self.today = today
        self.veolia.down = True
        with self.assertLogs("custom_components.veolia_compteur.coordinator", "ERROR"):
            await self._restart()
        self.assertIs(self.entry.state, ConfigEntryState.LOADED)
        self.assertIs(self.entry.runtime_data.last_update_success, False)

    async def test_restart_during_an_outage_keeps_the_last_readings(self):
        self.veolia.contract_start = date(2026, 1, 1)
        self._publish(date(2026, 1, 1), date(2026, 3, 18))
        await self._add_meter()
        await self._enable_all()
        await self._set_price(4, 365)
        before = self._states()
        self.assertEqual(before["daily"].state, str(float(self.veolia.litres[date(2026, 3, 18)])))
        saved = self._saved.read_text()
        for private in (*CREDENTIALS.values(), "90001", "METER", "PDS", "simulated"):
            self.assertNotIn(private, saved)

        await self._restart_during_outage(self.today)
        after = self._states()
        self.assertEqual(after.keys(), before.keys())
        for key, state in before.items():
            if key not in ("next_sync", "last_sync", "refresh"):
                self.assertEqual((state.state, state.attributes), (after[key].state, after[key].attributes), key)
        self.assertEqual(after["next_sync"].state, "unavailable")
        self.assertEqual(after["last_sync"].state, before["last_sync"].state)
        self.assertEqual(after["last_sync"].attributes["sync_status"], "failed")

        # A tariff edit still works on the restored days, without a sync.
        await self._set_price(5, 365)
        await self._assert_history(COST, self._costs(5, 365))
        await self._assert_history(WATER, self.veolia.litres)

        self.veolia.down = False
        self._publish(date(2026, 3, 19), date(2026, 3, 20))
        self.entry.runtime_data._backoff.retry_at = 0
        await self._sync(date(2026, 3, 21))
        self.assertEqual(self._states()["last_sync"].attributes["sync_status"], "ok")
        self.assertEqual(self._states()["daily"].state, str(float(self.veolia.litres[date(2026, 3, 20)])))
        await self._assert_history(WATER, self.veolia.litres)
        await self._assert_history(COST, self._costs(5, 365))

    async def test_restart_does_not_wait_for_veolia(self):
        self._publish(date(2026, 3, 1), date(2026, 3, 18))
        await self._add_meter()
        self.hass.config_entries.async_update_entry(self.entry, options={
            "price_per_m3": 4, "annual_fee": 365, "finances": True, "auto_forecast_price": True,
        })
        await self._settle()
        before = self._states()
        self._publish(date(2026, 3, 19), date(2026, 3, 20))
        self.today = date(2026, 3, 21)

        await self._restart_while_veolia_is_slow()
        states = self._states()
        self.assertEqual(states.keys(), before.keys())
        for key in ("index", "daily", "weekly", "monthly", "monthly_cost", "forecast_month", "last_sync"):
            self.assertEqual(states[key].state, before[key].state, key)
        self.assertEqual(states["last_sync"].attributes["sync_status"], "ok")
        self.assertNotIn("manual_available_at", states["last_sync"].attributes)
        # Neither invoices nor the price they give are saved: unavailable, never empty or wrong.
        for key in ("next_sync", "next_payment", "plan_active", "forecast_price_source", "forecast_month_cost"):
            self.assertEqual(states[key].state, "unavailable", key)
        with self.assertRaises(HomeAssistantError) as err:
            await self.entry.runtime_data.async_request_refresh()
        self.assertEqual(err.exception.translation_key, "refresh_busy")

        self.veolia.hold.set()
        self.veolia.hold = None
        await self._settle()
        states = self._states()
        self.assertEqual(states["daily"].state, str(float(self.veolia.litres[date(2026, 3, 20)])))
        for key in ("next_sync", "plan_active", "forecast_price_source", "forecast_month_cost"):
            self.assertNotEqual(states[key].state, "unavailable", key)
        await self._assert_history(WATER, self.veolia.litres)
        await self._assert_history(COST, self._costs(4, 365))

    async def test_settings_and_unload_during_the_first_sync(self):
        self._publish(date(2026, 3, 1), date(2026, 3, 18))
        await self._add_meter()
        await self._set_price(4, 365)
        await self._restart_while_veolia_is_slow()
        with patch.object(self, "_settle", self._settle_without_sync):
            await self._set_price(5, 365)
        coordinator = self.entry.runtime_data
        self.assertTrue(await self.hass.config_entries.async_unload(self.entry.entry_id))
        self.assertEqual(coordinator.consecutive_failures, 0)
        self.assertIs(self.entry.state, ConfigEntryState.NOT_LOADED)
        requests = self.veolia.gets
        self.veolia.hold.set()
        self.veolia.hold = None
        await self._settle()
        self.assertEqual(self.veolia.gets, requests)  # The cancelled sync sends nothing more.

        await self.hass.config_entries.async_setup(self.entry.entry_id)
        await self._settle()
        self.assertEqual(self._states()["last_sync"].attributes["sync_status"], "ok")
        await self._assert_history(WATER, self.veolia.litres)
        await self._assert_history(COST, self._costs(5, 365))

    async def test_restored_totals_expire_with_their_month(self):
        self.veolia.contract_start = date(2026, 1, 1)
        self._publish(date(2026, 1, 1), date(2026, 3, 18))
        await self._add_meter()
        await self._enable_all()
        daily = self._states()["daily"].state
        await self._restart_during_outage(date(2026, 4, 2))
        states = self._states()
        self.assertEqual((states["daily"].state, states["reading_delay"].state), (daily, "15"))
        self.assertEqual(states["reading_overdue"].state, "on")
        # March was incomplete at the last sync: it must not become "last month".
        for key in ("monthly", "yearly", "previous_month", "forecast_month", "max_month"):
            self.assertEqual(states[key].state, "unknown", key)

    async def test_refused_login_at_restart_keeps_readings_and_asks_to_sign_in(self):
        self._publish(date(2026, 3, 1), date(2026, 3, 18))
        await self._add_meter()
        daily = self._states()["daily"].state
        self.veolia.refuses_login = True
        with self.assertLogs("custom_components.veolia_compteur.coordinator", "ERROR"):
            await self._restart()
        self.assertEqual(self._states()["daily"].state, daily)
        self.assertEqual(self._states()["last_sync"].attributes["sync_status"], "reauth")
        flow, = self.hass.config_entries.flow.async_progress_by_handler(DOMAIN)
        self.assertEqual(flow["context"]["source"], "reauth")

        self.veolia.refuses_login = False
        result = await self.hass.config_entries.flow.async_configure(flow["flow_id"], {
            key: CREDENTIALS[key] for key in ("email", "password")
        })
        self.assertEqual(result["reason"], "reauth_successful")
        await self._settle()
        self.assertEqual(self._states()["last_sync"].attributes["sync_status"], "ok")

    async def test_unusable_saved_readings_are_ignored(self):
        self._publish(date(2026, 3, 1), date(2026, 3, 18))
        await self._add_meter()
        saved = json.loads(self._saved.read_text())
        for change in ({"daily": None}, {"day": "?"}, {"synced": 3}):
            with self.subTest(change=change):
                self.veolia.down = False
                self._saved.write_text(json.dumps({**saved, "data": {**saved["data"], **change}}))
                self.veolia.down = True
                with self.assertLogs("custom_components.veolia_compteur.coordinator", "WARNING"):
                    await self._restart()
                self.assertIs(self.entry.state, ConfigEntryState.SETUP_RETRY)
        self.veolia.down = False
        await self._restart()
        self.assertIs(self.entry.state, ConfigEntryState.LOADED)
        await self._assert_history(WATER, self.veolia.litres)

    async def test_removing_the_meter_deletes_its_saved_readings(self):
        self._publish(date(2026, 3, 1), date(2026, 3, 18))
        await self._add_meter()
        path = self._saved
        self.assertTrue(path.exists())
        await self.hass.config_entries.async_remove(self.entry.entry_id)
        await self._settle()
        self.assertFalse(path.exists())

    async def test_reading_older_than_the_correction_window_waits_for_a_restart(self):
        """Automatic syncs only reread the last 35 days, as documented in docs/energie-et-tarifs.md."""
        self.veolia.contract_start = date(2026, 1, 1)
        self._publish(date(2026, 1, 1), date(2026, 3, 18))
        late = self.veolia.litres.pop(date(2026, 1, 20))
        await self._add_meter()
        before = dict(self.veolia.litres)
        self.veolia.litres[date(2026, 1, 20)] = late
        await self._sync(date(2026, 3, 21))
        await self._assert_history(WATER, before)

        await self._restart()
        await self._assert_history(WATER, self.veolia.litres)

    async def test_window_moves_without_resetting_old_totals(self):
        """Days older than twelve months are no longer fetched but stay in the sums."""
        self.veolia.contract_start = date(2025, 1, 1)
        self._publish(date(2025, 1, 1), date(2025, 12, 30))
        self.today = date(2025, 12, 31)
        await self._add_meter()
        await self._set_price(4, 365)
        self._publish(date(2025, 12, 31), date(2026, 3, 14))
        await self._sync(date(2026, 3, 15))
        self.veolia.litres[date(2026, 3, 2)] += 60
        await self._sync(date(2026, 3, 16))
        await self._assert_history(WATER, self.veolia.litres)
        await self._assert_history(COST, self._costs(4, 365))

    async def test_new_year_without_yearly_totals(self):
        """The provider may answer 404 until the new year has its first totals."""
        self.veolia.contract_start = date(2026, 10, 1)
        self._publish(date(2026, 10, 1), date(2026, 12, 30))
        self.today = date(2026, 12, 31)
        await self._add_meter()
        await self._set_price(4, 365)

        self.veolia.totals_status[2027] = 404
        self._publish(date(2026, 12, 31), date(2026, 12, 31))
        await self._sync(date(2027, 1, 1))
        await self._assert_history(WATER, self.veolia.litres)
        await self._assert_history(COST, self._costs(4, 365))
        data = self.entry.runtime_data.data
        self.assertEqual(data.reading_date, date(2026, 12, 31))
        self.assertEqual((data.monthly, data.yearly, data.missing_months), (None, None, (1,)))
        for period in ("monthly", "yearly"):
            self.assertIsNone(data.estimated_cost(period, 4, 365))
        december = sum(v for d, v in self.veolia.litres.items() if d.month == 12) / 1000
        self.assertAlmostEqual(data.advanced["previous_month"][0], december)
        self.assertEqual(self.entry.runtime_data.forecasts, {})

        # Daily readings may come first: the totals stay unknown, not partial or zero.
        self._publish(date(2027, 1, 1), date(2027, 1, 2))
        self.today = date(2027, 1, 3)
        await self._restart()
        self.assertIs(self.entry.state, ConfigEntryState.LOADED)
        await self._assert_history(WATER, self.veolia.litres)
        await self._assert_history(COST, self._costs(4, 365))
        data = self.entry.runtime_data.data
        self.assertEqual((data.monthly, data.yearly), (None, None))
        self.assertIs(data.audit["consistency_problem"], True)

        del self.veolia.totals_status[2027]
        await self._sync(date(2027, 1, 4))
        january = sum(v for d, v in self.veolia.litres.items() if d.year == 2027) / 1000
        self.assertAlmostEqual(self.entry.runtime_data.data.yearly, january)

    async def test_missing_yearly_totals_are_an_error_outside_january(self):
        for today, status in ((date(2027, 1, 31), 503), (date(2027, 2, 1), 404)):
            with self.subTest(today=today, status=status):
                self.veolia.contract_start = date(2026, 12, 1)
                self.veolia.litres.clear()
                self.veolia.totals_status.clear()
                self._publish(date(2026, 12, 1), today - timedelta(days=2))
                self.today = today - timedelta(days=1)
                await self._add_meter()
                self.veolia.totals_status[2027] = status
                with self.assertLogs("custom_components.veolia_compteur.coordinator", "ERROR"):
                    await self._sync(today, success=False)
            await self.hass.config_entries.async_remove(self.entry.entry_id)
            get_instance(self.hass).async_clear_statistics([WATER, COST])
            await self._settle()

    async def test_migration_from_shifted_dates(self):
        """Version 1.7.1 stored each volume one day early."""
        self._publish(date(2026, 3, 1), date(2026, 3, 18))
        for metadata, expected in (
            (_volume_metadata("90001"), {d - timedelta(days=1): v for d, v in self.veolia.litres.items()}),
            (_cost_metadata("90001"), {
                d: self.veolia.litres[d + timedelta(days=1)] * 4 / 1000 + 1
                for d in days(date(2026, 3, 1), date(2026, 3, 17))
            }),
        ):
            total, points = 0, []
            for day, value in sorted(expected.items()):
                total += value
                points.append({"start": dt_util.start_of_local_day(day), "state": value, "sum": total})
            async_add_external_statistics(self.hass, metadata, points)
        await self._settle()

        await self.hass.config_entries.async_add(ConfigEntry(
            domain=DOMAIN, title="Veolia", unique_id="90001", version=2, minor_version=1, source=SOURCE_USER,
            data=CREDENTIALS, options={"price_per_m3": 4, "annual_fee": 365},
            discovery_keys={}, subentries_data=None,
        ))
        await self._settle()
        self.assertIs(self.entry.state, ConfigEntryState.LOADED)
        self.assertNotIn("restore_reading_dates", self.entry.data)
        await self._assert_history(WATER, self.veolia.litres)
        await self._assert_history(COST, self._costs(4, 365))

    async def test_interval_change_preserves_last_sync_timestamp(self):
        self._publish(date(2026, 3, 1), date(2026, 3, 18))
        await self._add_meter()
        before = self._states()
        gets = self.veolia.gets
        shifted = dt_util.utcnow() + timedelta(hours=1)
        with patch("homeassistant.util.dt.utcnow", return_value=shifted):
            flow = self.hass.config_entries.options
            result = await flow.async_init(self.entry.entry_id)
            result = await flow.async_configure(result["flow_id"], {"next_step_id": "settings"})
            result = await flow.async_configure(result["flow_id"], {"interval_hours": "12", "delay_limit": 4})
            self.assertIs(result["type"], FlowResultType.CREATE_ENTRY)
            await self._settle()
        after = self._states()
        self.assertEqual(after["last_sync"].state, before["last_sync"].state)
        self.assertNotEqual(after["next_sync"].state, before["next_sync"].state)
        self.assertEqual(self.veolia.gets, gets)

    async def test_prior_year_failure_retries_on_next_sync(self):
        self.veolia.contract_start = date(2025, 1, 1)
        self._publish(date(2025, 1, 1), date(2025, 12, 31))
        self._publish(date(2026, 1, 1), date(2026, 3, 18))
        self.veolia.totals_status[2025] = 503
        await self._add_meter()
        self.assertEqual(self._states()["previous_year"].state, "unknown")

        del self.veolia.totals_status[2025]
        await self._sync()
        expected = sum(v for d, v in self.veolia.litres.items() if d.year == 2025) / 1000
        self.assertAlmostEqual(float(self._states()["previous_year"].state), expected)

    async def test_restored_last_sync_matches_before_restart_across_second_boundary(self):
        self._publish(date(2026, 3, 1), date(2026, 3, 18))
        await self._add_meter()
        self._publish(date(2026, 3, 19), date(2026, 3, 19))
        coordinator = self.entry.runtime_data
        clock = [datetime(2026, 3, 20, 11, 0, 0, tzinfo=UTC)]
        save = coordinator._store.async_save

        async def slow_save(data):
            await save(data)
            clock[0] += timedelta(seconds=2)

        with (
            patch("homeassistant.util.dt.utcnow", side_effect=lambda: clock[0]),
            patch.object(coordinator._store, "async_save", side_effect=slow_save),
        ):
            await self._sync()
        before = self._states()["last_sync"].state
        self.assertEqual(before, "2026-03-20T11:00:00+00:00")

        await self._restart_while_veolia_is_slow()
        self.assertEqual(self._states()["last_sync"].state, before)
        self.veolia.hold.set()
        self.veolia.hold = None
        await self._settle()


if __name__ == "__main__":
    main()
