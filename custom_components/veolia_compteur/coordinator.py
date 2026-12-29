"""Poll meter readings and, by explicit opt-in, financial metadata."""

import asyncio
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from datetime import UTC, date, datetime, timedelta
import logging
from math import ceil
from time import monotonic

from aiohttp import DummyCookieJar

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_EMAIL, CONF_PASSWORD
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import ConfigEntryAuthFailed, ConfigEntryError, HomeAssistantError
from homeassistant.helpers.aiohttp_client import async_create_clientsession
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import (
    DataUpdateCoordinator,
    TimestampDataUpdateCoordinator,
    UpdateFailed,
)
from homeassistant.util import dt as dt_util

from . import finance, sessions
from .api import (
    ApiError, AuthState, InvalidCredentials, SubscriptionClient, VerificationRequired,
    search_communes,
)
from .const import (
    CONF_ANNUAL_FEE,
    CONF_AUTO_PRICE,
    CONF_FINANCES,
    CONF_PORTAL,
    CONF_PRICE_PER_M3,
    CONF_TARIFFS,
    CORRECTION_WINDOW,
    DEFAULT_PORTAL,
    DOMAIN,
    HISTORY_MONTHS,
)
from .models import (
    MeterData, month_start, parse_readings, restore_dates, snapshot_rows, tariff_on, usage_alerts,
)
from .polling import MANUAL_COOLDOWN, Backoff, interval_hours, next_delay, retry_delay
from .portals import PORTALS
from .statistics import async_previous, async_restore_dates, async_store, async_store_costs, statistic_id

_LOGGER = logging.getLogger(__name__)


@contextmanager
def _api_errors() -> Iterator[None]:
    """A challenge needs a user, not another automatic login attempt."""
    try:
        yield
    except (InvalidCredentials, VerificationRequired) as exc:
        raise ConfigEntryAuthFailed(str(exc)) from None
    except ApiError as exc:
        raise UpdateFailed(str(exc), retry_after=exc.retry_after) from None
    except TimeoutError:
        raise UpdateFailed("Délai de réponse Veolia dépassé") from None


def snapshot_store(hass: HomeAssistant, entry_id: str) -> Store[dict]:
    """The last successful sync's readings, without account or billing details."""
    return Store(hass, 1, f"{DOMAIN}.{entry_id}", private=True, atomic_writes=True)


def _session(hass: HomeAssistant, *, auto_cleanup: bool):
    return async_create_clientsession(
        hass, verify_ssl=True, auto_cleanup=auto_cleanup,
        cookie_jar=DummyCookieJar(), trust_env=False,
    )


async def async_lookup_communes(hass: HomeAssistant, query: str) -> dict[str, str]:
    """No credentials, subscription state or cookies are shared with the directory."""
    session = _session(hass, auto_cleanup=False)
    try:
        with _api_errors():
            return await search_communes(session, query)
    finally:
        session.detach()


def _client(
    hass: HomeAssistant, credentials: Mapping[str, str], *, auto_cleanup: bool,
    auth: AuthState | None = None,
) -> SubscriptionClient:
    """Isolate cookies and authorization while using Home Assistant's TLS connector."""
    return SubscriptionClient(
        credentials[CONF_EMAIL],
        credentials[CONF_PASSWORD],
        portal=credentials.get(CONF_PORTAL, DEFAULT_PORTAL),
        auth=auth,
        session=_session(hass, auto_cleanup=auto_cleanup),
    )


async def async_login(
    hass: HomeAssistant, credentials: Mapping[str, str], selected: str | None = None,
    *, auth: AuthState, code: str | None = None,
) -> SubscriptionClient:
    """Keep only the flow's authentication state between forms, never its transport."""
    client = _client(hass, credentials, auto_cleanup=False, auth=auth)
    try:
        if code is not None:
            await client.respond(code)
        await client.connect(selected)
        return client
    finally:
        client.take_auth()
        client.clear_credentials()
        client.session.detach()


class VeoliaCoordinator(TimestampDataUpdateCoordinator[MeterData]):
    """Share one account refresh between all meter sensors."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=timedelta(hours=interval_hours(entry.options)),
            # The sync timestamps advance even if the published volume is identical.
            always_update=True,
        )
        self.entry = entry
        try:
            portal = PORTALS[entry.data.get(CONF_PORTAL, DEFAULT_PORTAL)]
            self._subscription = portal.subscription(entry.unique_id)
        except (KeyError, TypeError, ValueError):
            raise ConfigEntryError("Portail ou abonnement Veolia invalide") from None
        self._client = _client(
            hass, entry.data, auto_cleanup=False,
            auth=sessions.claim(hass, entry.unique_id, entry.data),
        )
        entry.async_on_unload(self._client.clear_credentials)
        entry.async_on_unload(self._client.session.detach)
        self._store = snapshot_store(hass, entry.entry_id)
        self._snapshot: dict | None = None
        self._synced: datetime | None = None
        self._volumes: dict[date, float] = {}
        self._months: dict[date, list[dict]] = {}
        self._prior_months: tuple[date, list[dict]] | None = None
        self._cost_lock = asyncio.Lock()
        self._manual_rates = self._rate_settings()
        self._backoff = Backoff.for_entry(hass, entry.entry_id)
        self._manual_after = 0.0
        self._manual_available_at: datetime | None = None
        self._manual = False
        self._polling = False
        # Saved readings are shown while the first sync runs in the background.
        self.first_sync_pending = False
        self._blocked = False
        self._interval = interval_hours(entry.options)
        self._next_poll: datetime | None = None
        self._correction_day: date | None = None
        self._finance_fetch_day: date | None = None
        self._auth_report: dict = {}
        self.finances_enabled = entry.options.get(CONF_FINANCES) is True
        self._finances = finance.Finances()
        self._finance_issues: dict[str, str | int] = {}
        self._finance_day: date | None = None
        self._finance_summary: dict = {}
        self._forecast_day: date | None = None
        self._forecasts: dict[str, float] = {}
        self._alerts: dict | None = None
        self.last_failure = None
        self.device_info = DeviceInfo(
            identifiers={(DOMAIN, str(entry.unique_id))},
            manufacturer="Veolia",
            name=entry.title,
        )

    async def async_restore(self) -> bool:
        """Rebuild the last successful sync, for a restart while Veolia is unreachable."""
        if self.entry.data.get("restore_reading_dates"):
            return False
        try:
            if (saved := await self._store.async_load()) is None:
                return False
            synced = datetime.fromisoformat(saved["synced"])
            # Keep the sync's own calendar day: totals it did not cover must expire, as
            # they do without a restart, instead of passing for a complete later month.
            synced_day = date.fromisoformat(saved["day"])
            first_day = date.fromisoformat(saved["contract_start"])
            recorded = await async_previous(self.hass, statistic_id(str(self.entry.unique_id)))
            data, volumes = parse_readings(
                saved["daily"], saved["monthly"], max(first_day, month_start(synced_day, HISTORY_MONTHS - 1)),
                synced_day, contract_start=first_day, recorded=recorded,
            )
        except (AttributeError, HomeAssistantError, KeyError, NotImplementedError, TypeError, ValueError):
            _LOGGER.warning("Derniers relevés Veolia enregistrés illisibles, ils sont ignorés")
            return False
        if synced.tzinfo is None or (data.reading_date is None and data.index_date is None):
            return False
        self._volumes = {day: row[0] for day, row in recorded.items() if day <= synced_day}
        self._volumes.update(volumes)
        self.data = data
        self.last_update_success_time = synced
        self.first_sync_pending = True
        return True

    @property
    def consecutive_failures(self) -> int:
        return self._backoff.failures

    def _set_delay(self) -> None:
        self._interval = interval_hours(self.entry.options)
        now = dt_util.now()
        self.update_interval = max(
            next_delay(now, self._interval, self.entry.entry_id),
            timedelta(seconds=max(0, ceil(self._backoff.retry_at - monotonic()) + 1)),
        )
        self._next_poll = now.astimezone(UTC) + self.update_interval

    @callback
    def async_update_listeners(self) -> None:
        """Align the live sync timestamp with the saved snapshot before notifying entities."""
        if self._synced is not None:
            self.last_update_success_time = self._synced
            self._synced = None
        super().async_update_listeners()

    def reschedule(self) -> None:
        """Changing a preference should not request a login or reset a failed poll."""
        if (
            self._interval != interval_hours(self.entry.options)
            and self.last_update_success
            and not self.first_sync_pending
        ):
            self._set_delay()
            # Re-arm the poll timer without moving last_update_success_time forward.
            DataUpdateCoordinator.async_set_updated_data(self, self.data)
        else:
            self.async_update_listeners()

    @property
    def sync_attributes(self) -> dict[str, str]:
        """Only publish local state and a deadline, never provider errors."""
        if self._blocked:
            return {"sync_status": "reauth"}
        attrs = {"sync_status": "ok" if self.last_update_success else "failed"}
        if self._manual_available_at is not None:
            attrs["manual_available_at"] = self._manual_available_at.isoformat()
        return attrs

    async def async_request_refresh(self) -> None:
        """Explain a refused manual request without exposing provider messages."""
        if self._blocked:
            raise HomeAssistantError(translation_domain=DOMAIN, translation_key="refresh_reauth")
        now = monotonic()
        if self._manual or self._polling:
            raise HomeAssistantError(translation_domain=DOMAIN, translation_key="refresh_busy")
        delay = ceil(max(self._backoff.retry_at, self._manual_after) - now)
        if delay > 0:
            raise HomeAssistantError(
                translation_domain=DOMAIN, translation_key="refresh_wait",
                translation_placeholders={"seconds": str(delay)},
            )
        self._manual = True
        try:
            # Core may report a failed refresh through last_update_success.
            await self.async_refresh()
            if self._blocked:
                raise HomeAssistantError(translation_domain=DOMAIN, translation_key="refresh_reauth")
            if not self.last_update_success:
                raise HomeAssistantError(translation_domain=DOMAIN, translation_key="refresh_failed")
        finally:
            self._manual = False

    def invalidate_calculations(self) -> None:
        """Recompute on the next state read after a sync or a tariff edit."""
        self._finance_day = None
        self._finance_summary = {}
        self._forecast_day = None
        self._forecasts = {}
        self._alerts = None

    @property
    def forecasts(self) -> dict[str, float]:
        """Compute all projections once per reading, option change or local date."""
        today = dt_util.now().date()
        if self._forecast_day != today:
            options = self.entry.options
            self._forecasts = self.data.forecasts(
                options.get(CONF_PRICE_PER_M3), options.get(CONF_ANNUAL_FEE, 0.0),
                self.forecast_history,
            )
            self._forecast_day = today
        return self._forecasts

    @property
    def alerts(self) -> dict:
        """All alert states and attributes share the same reading and settings."""
        if self._alerts is None:
            self._alerts = usage_alerts(self.data.daily_volumes, self.data.reading_date, self.entry.options)
        return self._alerts

    def _rate_settings(self):
        options = self.entry.options
        return (options.get(CONF_PRICE_PER_M3), options.get(CONF_ANNUAL_FEE),
                options.get(CONF_TARIFFS))

    def manual_rates_changed(self) -> bool:
        """Only manual tariff edits may trigger a historical cost recalculation."""
        previous, self._manual_rates = self._manual_rates, self._rate_settings()
        return previous != self._manual_rates

    @property
    def forecast_history(self):
        """A temporary rate effective tomorrow; never used by Recorder or past costs."""
        options = self.entry.options
        history = options.get(CONF_TARIFFS)
        if options.get(CONF_AUTO_PRICE) is not True:
            return history
        summary = self.finance_summary
        if summary.get("forecast_price_source") not in ("confirmed_bill", "estimated_bill"):
            return history
        tomorrow = dt_util.now().date() + timedelta(days=1)
        _, fee = tariff_on(tomorrow, None, options.get(CONF_ANNUAL_FEE), history)
        return {
            tomorrow.isoformat(): {
                CONF_PRICE_PER_M3: summary["estimated_variable_price"],
                CONF_ANNUAL_FEE: fee,
            },
            **(history or {}),
        }

    @property
    def finance_summary(self) -> dict:
        """Share a calendar-day snapshot, including at the local New Year."""
        options = self.entry.options
        if not self.finances_enabled or options.get(CONF_FINANCES) is not True:
            return {}
        today = dt_util.now().date()
        if self._finance_day != today:
            self._finance_summary = self._finances.summary(
                today, self.data.daily_volumes, options.get(CONF_PRICE_PER_M3),
                options.get(CONF_ANNUAL_FEE), options.get(CONF_TARIFFS),
                automatic=options.get(CONF_AUTO_PRICE) is True,
            )
            self._finance_day = today
        return self._finance_summary

    def _report_finances(self, resource: str, issue: str | int) -> None:
        """Log a change once, with neither content nor dates. Zero means no issue."""
        if self._finance_issues.get(resource, 0) == issue:
            return
        self._finance_issues[resource] = issue
        if isinstance(issue, str):
            label = {"invoices": "factures", "periods": "périodes facturées", "plan": "échéancier"}[resource]
            _LOGGER.warning("Finances Veolia indisponibles (%s) : %s", label, issue)
        elif issue:
            _LOGGER.warning(
                "%d facture(s) d’eau Veolia ignorée(s) car illisible(s) ou en double. "
                "Les résultats qui peuvent en dépendre restent inconnus", issue,
            )

    async def _fetch_finances(self) -> None:
        """Independent optional reads. Never retain a raw document or a stale plan."""
        snapshot = finance.Finances()
        complete = True
        for resource, parse in (
            ("invoices", finance.invoices), ("periods", finance.periods), ("plan", finance.plan),
        ):
            if self.entry.options.get(CONF_FINANCES) is not True or self._backoff.retry_at > monotonic():
                complete = False
                break
            try:
                async with asyncio.timeout(8):
                    parsed = parse(await self._client.finance(resource))
                setattr(snapshot, resource, parsed)
                self._report_finances(resource, len(getattr(parsed, "ignored", ())))
            except (VerificationRequired, InvalidCredentials) as exc:
                raise ConfigEntryAuthFailed(str(exc)) from None
            except ApiError as exc:
                complete = False
                self._report_finances(resource, "lecture impossible")
                if exc.retry_after is not None:
                    self._backoff.defer(self.hass, self.entry.entry_id, exc.retry_after)
                    break
            except TimeoutError:
                complete = False
                self._report_finances(resource, "délai dépassé")
            except ValueError:
                self._report_finances(resource, "format inattendu")
        self._finances = snapshot
        if complete:
            self._finance_fetch_day = dt_util.now().date()

    @property
    def next_sync(self) -> datetime | None:
        """Estimate the next scheduled poll following a successful refresh."""
        if (
            self.entry.pref_disable_polling
            or not self.last_update_success
            or self.last_update_success_time is None
            or self.update_interval is None
        ):
            return None
        return self._next_poll

    async def async_update_costs(self, contract_start: date, *, rewrite: bool = False) -> None:
        """Recalculate from cached daily volumes, including after a tariff edit."""
        async with self._cost_lock:
            options = self.entry.options
            price = options.get(CONF_PRICE_PER_M3)
            if price is None or not self._volumes:
                return
            start = max(contract_start, month_start(dt_util.now().date(), HISTORY_MONTHS - 1))
            try:
                await async_store_costs(
                    self.hass,
                    str(self.entry.unique_id),
                    self._volumes,
                    start,
                    price,
                    options.get(CONF_ANNUAL_FEE, 0.0),
                    options.get(CONF_TARIFFS),
                    rewrite=rewrite,
                )
            except HomeAssistantError:
                _LOGGER.warning("Import des coûts Veolia impossible, nouvel essai à la prochaine synchronisation")

    async def _async_update_data(self) -> MeterData:
        if self._blocked:
            raise ConfigEntryAuthFailed("Réauthentification Veolia requise")
        remaining = self._backoff.retry_at - monotonic()
        if remaining > 0:
            raise UpdateFailed("Nouvel essai Veolia différé", retry_after=ceil(remaining) + 1)
        self._polling = True
        try:
            data = await self._fetch_meter()
            if (
                self.finances_enabled and self.entry.options.get(CONF_FINANCES) is True
                and (self._manual or self._finance_fetch_day != dt_util.now().date())
                and self._backoff.retry_at <= monotonic()
            ):
                await self._fetch_finances()
            elif self._finance_fetch_day != dt_util.now().date():
                # A rate limit on an earlier endpoint may have skipped this day's plan.
                self._finances = finance.Finances()
            # Even when the plan is cached, new daily readings affect comparisons.
            self.invalidate_calculations()
        except ConfigEntryAuthFailed:
            self._blocked = True
            self._auth_report = self.auth_report()
            if self._client.auth.pending:
                sessions.offer(
                    self.hass, self.entry.unique_id, self.entry.data, self._client.take_auth(),
                    reauth_id=self.entry.entry_id,
                )
            self._client.clear_credentials()
            self._backoff.failures += 1
            self.last_failure = "ConfigEntryAuthFailed"
            raise
        except (UpdateFailed, TimeoutError) as exc:
            self._backoff.failures += 1
            self.last_failure = type(exc).__name__
            delay = retry_delay(
                self.consecutive_failures, getattr(exc, "retry_after", None), self.entry.entry_id
            )
            self._backoff.defer(self.hass, self.entry.entry_id, delay)
            raise UpdateFailed("Synchronisation Veolia différée", retry_after=delay + 1) from None
        finally:
            self._polling = self.first_sync_pending = False
            now = monotonic()
            self._manual_after = now + MANUAL_COOLDOWN
            # Keep monotonic time for enforcement and a stable UTC instant for the UI.
            # Rounding first: (now + 300) - now may exceed 300 by a float error.
            delay = ceil(round(max(self._manual_after, self._backoff.retry_at) - now, 3))
            self._manual_available_at = dt_util.now().astimezone(UTC) + timedelta(seconds=delay)
        self._backoff.success(self.hass, self.entry.entry_id)
        self._set_delay()
        synced = dt_util.utcnow()
        self._synced = synced
        if self._snapshot is not None:
            # Store logs a failed write itself: the readings are still good to show.
            await self._store.async_save({"synced": synced.isoformat(), **self._snapshot})
        return data

    def auth_report(self) -> dict:
        """Allowlisted booleans and challenge type, never raw provider fields."""
        if self._blocked and self._auth_report:
            return self._auth_report
        auth = self._client.auth
        return {
            "challenge_type": auth.challenge_type,
            "challenge_completed": auth.verified,
            "subsequent_challenge": auth.challenged_again,
            "refresh_available": bool(auth.refresh),
            "refresh_succeeded": auth.refreshed,
            "device_metadata_received": auth.device_offered,
            "reauth_required": self._blocked,
        }

    async def _fetch_meter(self) -> MeterData:
        client = self._client
        with _api_errors():
            await client.connect(self._subscription)
        if str(client.account_data.id_abonnement) != self._subscription:
            raise UpdateFailed("L’abonnement Veolia a changé")
        # Recorder uses the stable HA key, never the unqualified PMM number.
        subscription = str(self.entry.unique_id)

        today = dt_util.now().date()
        try:
            first_day = date.fromisoformat(client.account_data.date_debut_abonnement[:10])
        except (ValueError, TypeError):
            raise UpdateFailed("Date de début du contrat Veolia invalide") from None

        previous = await async_previous(self.hass, statistic_id(subscription))
        start = max(first_day, month_start(today, HISTORY_MONTHS - 1))
        migrating = self.entry.data.get("restore_reading_dates", False)
        refresh = start
        if previous and not migrating and self._months:
            # Catch up after downtime as well as importing recent corrections.
            refresh = max(start, min(max(previous), today - CORRECTION_WINDOW))

        daily = []
        months = {}
        sweep = self._manual or self._correction_day != today
        with _api_errors():
            async with asyncio.timeout(90):
                # A new year may have no totals yet. From February, a 404 is an error again.
                monthly = await client.consumption(today.year, may_be_missing=today.month == 1)
                for offset in range(HISTORY_MONTHS):
                    month = month_start(today, offset)
                    if month < month_start(start):
                        break
                    if (
                        month not in self._months or month == month_start(today)
                        or (sweep and month >= month_start(refresh))
                    ):
                        months[month] = await client.consumption(month.year, month.month)
                    else:
                        months[month] = self._months[month]
                    daily.extend(months[month])

        # Optional comparative data must never block the current meter import.
        if first_day.year < today.year:
            if (
                self._prior_months is None or self._prior_months[0].year != today.year
                or (today - self._prior_months[0]).days >= 7
            ):
                try:
                    async with asyncio.timeout(10):
                        prior = await client.consumption(today.year - 1)
                except (VerificationRequired, InvalidCredentials) as exc:
                    raise ConfigEntryAuthFailed(str(exc)) from None
                except (ApiError, TimeoutError) as exc:
                    if isinstance(exc, ApiError) and exc.retry_after is not None:
                        self._backoff.defer(self.hass, self.entry.entry_id, exc.retry_after)
                    prior = (self._prior_months[1] if self._prior_months and
                             self._prior_months[0].year == today.year else [])
                else:
                    self._prior_months = (today, prior)
            else:
                prior = self._prior_months[1]
            monthly = [*prior, *monthly]

        recorded = restore_dates(previous) if migrating else previous
        data, volumes = parse_readings(
            daily, monthly, start, today, contract_start=first_day, recorded=recorded
        )
        if data.reading_date is None and data.index_date is None:
            raise UpdateFailed("Aucun relevé journalier communiqué par Veolia")
        self._months = months
        self._correction_day = today
        self._snapshot = {
            "day": today.isoformat(),
            "contract_start": first_day.isoformat(),
            **snapshot_rows(daily, monthly),
        }
        if migrating:
            if not volumes:
                raise UpdateFailed("Migration en attente de volumes journaliers")
            merged = {day: row[0] for day, row in recorded.items()}
            merged.update(volumes)
            await async_restore_dates(self.hass, subscription, previous, merged)
            self._volumes = merged
            entry_data = dict(self.entry.data)
            entry_data.pop("restore_reading_dates")
            self.hass.config_entries.async_update_entry(self.entry, data=entry_data)
            await self.async_update_costs(first_day)
            return data
        try:
            async_store(self.hass, subscription, previous, volumes)
        except HomeAssistantError:
            _LOGGER.warning(
                "Import de l’historique Veolia impossible, nouvel essai au prochain relevé"
            )
        self._volumes = {day: row[0] for day, row in previous.items() if day <= today}
        self._volumes.update(volumes)
        await self.async_update_costs(first_day)
        return data
