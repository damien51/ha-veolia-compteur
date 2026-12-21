"""Poll meter readings and, by explicit opt-in, financial metadata."""

import asyncio
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from datetime import date, datetime, timedelta
import logging
from time import monotonic

from aiohttp import DummyCookieJar

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_EMAIL, CONF_PASSWORD
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed, ConfigEntryError, HomeAssistantError
from homeassistant.helpers.aiohttp_client import async_create_clientsession
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import TimestampDataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from . import finance
from .api import ApiError, InvalidCredentials, SubscriptionClient, search_communes
from .api import ChooseSubscription as ChooseSubscription  # Re-export for config_flow.
from .const import (
    CONF_ANNUAL_FEE,
    CONF_FINANCES,
    CONF_INTERVAL_HOURS,
    CONF_PORTAL,
    CONF_PRICE_PER_M3,
    CONF_TARIFFS,
    CORRECTION_WINDOW,
    DEFAULT_INTERVAL_HOURS,
    DEFAULT_PORTAL,
    DOMAIN,
    HISTORY_MONTHS,
)
from .models import MeterData, month_start, parse_readings, restore_dates
from .portals import PORTALS
from .statistics import async_previous, async_restore_dates, async_store, async_store_costs, statistic_id

_LOGGER = logging.getLogger(__name__)


@contextmanager
def _api_errors() -> Iterator[None]:
    """Only confirmed credential failures should stop automatic polling."""
    try:
        yield
    except InvalidCredentials as exc:
        raise ConfigEntryAuthFailed(str(exc)) from None
    except ApiError as exc:
        raise UpdateFailed(str(exc), retry_after=exc.retry_after) from None
    except TimeoutError:
        raise UpdateFailed("Délai de réponse Veolia dépassé") from None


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
    hass: HomeAssistant, credentials: Mapping[str, str], *, auto_cleanup: bool
) -> SubscriptionClient:
    """Isolate cookies and authorization while using Home Assistant's TLS connector."""
    return SubscriptionClient(
        credentials[CONF_EMAIL],
        credentials[CONF_PASSWORD],
        portal=credentials.get(CONF_PORTAL, DEFAULT_PORTAL),
        session=_session(hass, auto_cleanup=auto_cleanup),
    )


async def async_login(
    hass: HomeAssistant, credentials: Mapping[str, str], selected: str | None = None
) -> SubscriptionClient:
    """Config flows only need the verified subscription, not a live session."""
    client = _client(hass, credentials, auto_cleanup=False)
    try:
        with _api_errors():
            await client.connect(selected)
        return client
    finally:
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
            update_interval=self.configured_interval(entry),
            # The sync timestamps advance even if the published volume is identical.
            always_update=True,
        )
        self.entry = entry
        try:
            portal = PORTALS[entry.data.get(CONF_PORTAL, DEFAULT_PORTAL)]
            self._subscription = portal.subscription(entry.unique_id)
        except (KeyError, TypeError, ValueError):
            raise ConfigEntryError("Portail ou abonnement Veolia invalide") from None
        self._client = _client(hass, entry.data, auto_cleanup=True)
        entry.async_on_unload(self._client.clear_credentials)
        self._volumes: dict[date, float] = {}
        self._months: dict[date, list[dict]] = {}
        self._prior_months: tuple[date, list[dict]] | None = None
        self._cost_lock = asyncio.Lock()
        self._retry_at = 0.0
        self.finances_enabled = entry.options.get(CONF_FINANCES) is True
        self._finances = finance.Finances()
        self._finance_day: date | None = None
        self._finance_summary: dict = {}
        self.consecutive_failures = 0
        self.last_failure = None
        self.device_info = DeviceInfo(
            identifiers={(DOMAIN, str(entry.unique_id))},
            manufacturer="Veolia",
            name=entry.title,
        )

    @staticmethod
    def configured_interval(entry: ConfigEntry) -> timedelta:
        """Keep the original six-hour cadence for existing installations."""
        hours = entry.options.get(CONF_INTERVAL_HOURS, DEFAULT_INTERVAL_HOURS)
        return timedelta(hours=int(hours))

    def invalidate_finance_summary(self) -> None:
        """Recompute on the next state read after a sync or a tariff edit."""
        self._finance_day = None
        self._finance_summary = {}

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
                options.get(CONF_ANNUAL_FEE, 0), options.get(CONF_TARIFFS),
            )
            self._finance_day = today
        return self._finance_summary

    async def _fetch_finances(self) -> None:
        """Independent optional reads. Never retain a raw document or a stale plan."""
        snapshot = finance.Finances()
        for resource, parse in (
            ("invoices", finance.invoices), ("periods", finance.periods), ("plan", finance.plan),
        ):
            if self.entry.options.get(CONF_FINANCES) is not True or self._retry_at > monotonic():
                break
            try:
                async with asyncio.timeout(8):
                    setattr(snapshot, resource, parse(await self._client.finance(resource)))
            except ApiError as exc:
                if exc.retry_after is not None:
                    self._retry_at = monotonic() + exc.retry_after
                    break
            except InvalidCredentials:
                break
            except (TimeoutError, ValueError):
                continue
        self._finances = snapshot
        self.invalidate_finance_summary()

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
        return self.last_update_success_time + self.update_interval

    async def async_update_costs(self, contract_start: date) -> None:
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
                )
            except HomeAssistantError:
                _LOGGER.warning("Import des coûts Veolia impossible, nouvel essai à la prochaine synchronisation")

    async def _async_update_data(self) -> MeterData:
        # Manual refreshes also need to respect the server's cooldown.
        remaining = self._retry_at - monotonic()
        if remaining > 0:
            raise UpdateFailed("Nouvel essai Veolia différé", retry_after=max(1, remaining))
        try:
            data = await self._fetch_meter()
            if self.finances_enabled:
                await self._fetch_finances()
        except Exception as exc:
            if isinstance(exc, UpdateFailed) and exc.retry_after is not None:
                self._retry_at = monotonic() + exc.retry_after
            self.consecutive_failures += 1
            self.last_failure = type(exc).__name__
            raise
        self.consecutive_failures = 0
        return data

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
        with _api_errors():
            async with asyncio.timeout(90):
                monthly = await client.consumption(today.year)
                for offset in range(HISTORY_MONTHS):
                    month = month_start(today, offset)
                    if month < month_start(start):
                        break
                    if month >= month_start(refresh) or month not in self._months:
                        months[month] = await client.consumption(month.year, month.month)
                    else:
                        months[month] = self._months[month]
                    daily.extend(months[month])

        # Optional comparative data must never block the current meter import.
        if first_day.year < today.year:
            if self._prior_months is None or self._prior_months[0] != today:
                try:
                    async with asyncio.timeout(10):
                        prior = await client.consumption(today.year - 1)
                except (ApiError, InvalidCredentials, TimeoutError) as exc:
                    if isinstance(exc, ApiError) and exc.retry_after is not None:
                        self._retry_at = monotonic() + exc.retry_after
                    prior = (self._prior_months[1] if self._prior_months and
                             self._prior_months[0].year == today.year else [])
                self._prior_months = (today, prior)
            monthly = [*self._prior_months[1], *monthly]

        recorded = restore_dates(previous) if migrating else previous
        data, volumes = parse_readings(
            daily, monthly, start, today, contract_start=first_day, recorded=recorded
        )
        if data.reading_date is None and data.index_date is None:
            raise UpdateFailed("Aucun relevé journalier communiqué par Veolia")
        self._months = months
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
