"""Poll only the consumption routes of the national Veolia customer portal."""

import asyncio
from collections.abc import Mapping
from contextvars import ContextVar
from datetime import date, datetime, timedelta
import logging
from typing import Any
from urllib.parse import quote

from aiohttp import ClientError
from veolia_api import VeoliaAPI
from veolia_api.constants import BACKEND_ISTEFR, GET, TYPE_FRONT
from veolia_api.exceptions import (
    VeoliaAPIError,
    VeoliaAPIInvalidCredentialsError,
    VeoliaAPITokenError,
)

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_EMAIL, CONF_PASSWORD
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed, HomeAssistantError
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import TimestampDataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .const import (
    CONF_ANNUAL_FEE,
    CONF_INTERVAL_HOURS,
    CONF_PRICE_PER_M3,
    CONF_TARIFFS,
    CORRECTION_WINDOW,
    DEFAULT_INTERVAL_HOURS,
    DOMAIN,
    HISTORY_MONTHS,
    PORTAL,
)
from .models import MeterData, month_start, parse_readings, restore_dates, subscriptions
from .statistics import async_previous, async_restore_dates, async_store, async_store_costs, statistic_id

_LOGGER = logging.getLogger(__name__)


class ChooseSubscription(Exception):
    """Stop discovery before loading any meter's billing details."""

    def __init__(self, choices):
        super().__init__("Subscription selection required")
        self.choices = tuple(choices)


class SubscriptionClient(VeoliaAPI):
    """Adapt the first-contract-only lookup in pinned veolia-api 2.1.1."""

    selected: str | None = None

    async def _account_json(self, path):
        response = await self._send_request(url=f"{BACKEND_ISTEFR}/{path}", method=GET)
        async with response:
            if response.status == 401:
                raise ConfigEntryAuthFailed("Session Veolia refusée")
            if response.status != 200:
                raise UpdateFailed("Compte Veolia indisponible")
            return await response.json()

    async def _get_client_data(self):
        choices = subscriptions(await self._account_json(f"espace-client?type-front={TYPE_FRONT}"))
        if not choices:
            raise UpdateFailed("Aucun compteur Veolia exploitable")
        if self.selected is None and len(choices) > 1:
            raise ChooseSubscription(choices)
        key = self.selected if self.selected is not None else next(iter(choices))
        if key not in choices:
            raise ConfigEntryAuthFailed("Abonnement absent de ce compte")
        billing = await self._account_json(f"abonnements/{quote(key, safe='')}/facturation")
        if not billing.get("numero_pds") or not billing.get("date_debut_abonnement"):
            raise UpdateFailed("Contrat Veolia incomplet")
        account = self.account_data
        account.contact_id, account.tiers_id, account.numero_compteur = choices[key]
        account.id_abonnement = key
        account.numero_pds = billing["numero_pds"]
        account.date_debut_abonnement = billing["date_debut_abonnement"]


async def async_login(
    hass: HomeAssistant, credentials: Mapping[str, str], selected: str | None = None
) -> VeoliaAPI:
    """Authenticate without logging request bodies or authentication headers."""
    client = SubscriptionClient(
        credentials[CONF_EMAIL],
        credentials[CONF_PASSWORD],
        session=async_get_clientsession(hass),
        portal_url=PORTAL,
    )
    client.selected = selected
    # veolia-api 2.1.1 logs the complete login payload at DEBUG. Limit the
    # filter to this task and remove it even on cancellation or timeout.
    logger = logging.getLogger(VeoliaAPI.__module__)
    logging_in = ContextVar("veolia_login", default=False)
    scope = logging_in.set(True)

    def safe_log(record: logging.LogRecord) -> bool:
        return not (logging_in.get() and record.levelno <= logging.DEBUG)

    logger.addFilter(safe_log)
    try:
        async with asyncio.timeout(35):
            if not await client.login():
                raise UpdateFailed("Abonnement Veolia introuvable")
    except (VeoliaAPIInvalidCredentialsError, VeoliaAPITokenError):
        raise ConfigEntryAuthFailed("Connexion Veolia refusée") from None
    except (VeoliaAPIError, ClientError, TimeoutError, OSError):
        raise UpdateFailed("Connexion à Veolia impossible") from None
    except (ValueError, KeyError, TypeError, IndexError, AttributeError):
        raise UpdateFailed("Réponse du compte Veolia incomplète") from None
    finally:
        logger.removeFilter(safe_log)
        logging_in.reset(scope)
    return client


async def _consumption(
    client: VeoliaAPI, year: int, month: int | None = None
) -> list[dict[str, Any]]:
    """Request one period, including the first partial subscription month."""
    account = client.account_data
    subscription = quote(str(account.id_abonnement), safe="")
    period = "mensuelles" if month is None else "journalieres"
    params = {
        "annee": str(year),
        "numero-pds": str(account.numero_pds),
        "date-debut-abonnement": str(account.date_debut_abonnement),
    }
    if month is not None:
        params["mois"] = str(month)
    async with client.session.get(
        f"{BACKEND_ISTEFR}/consommations/{subscription}/{period}",
        params=params,
        headers={"Authorization": f"Bearer {account.access_token}"},
        allow_redirects=False,
    ) as response:
        if response.status == 401:
            raise ConfigEntryAuthFailed("Session Veolia refusée")
        if response.status == 204 or (month is not None and response.status == 404):
            # Missing archives are not days of zero usage.
            return []
        if response.status != 200:
            raise UpdateFailed(f"Relevés Veolia indisponibles (HTTP {response.status})")
        rows = await response.json()
    if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
        raise UpdateFailed("Format des relevés Veolia inattendu")
    return rows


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
        self._volumes: dict[date, float] = {}
        self._months: dict[date, list[dict]] = {}
        self._prior_months: tuple[date, list[dict]] | None = None
        self._cost_lock = asyncio.Lock()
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
        try:
            data = await self._fetch_meter()
        except Exception as exc:
            self.consecutive_failures += 1
            self.last_failure = type(exc).__name__
            raise
        self.consecutive_failures = 0
        return data

    async def _fetch_meter(self) -> MeterData:
        client = await async_login(self.hass, self.entry.data, self.entry.unique_id)
        subscription = str(client.account_data.id_abonnement)
        if subscription != self.entry.unique_id:
            raise ConfigEntryAuthFailed("L’abonnement Veolia a changé")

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
        try:
            async with asyncio.timeout(90):
                monthly = await _consumption(client, today.year)
                for offset in range(HISTORY_MONTHS):
                    month = month_start(today, offset)
                    if month < month_start(start):
                        break
                    if month >= month_start(refresh) or month not in self._months:
                        months[month] = await _consumption(client, month.year, month.month)
                    else:
                        months[month] = self._months[month]
                    daily.extend(months[month])
        except (ClientError, TimeoutError, OSError, ValueError):
            raise UpdateFailed("Téléchargement des relevés Veolia impossible") from None

        # Optional comparative data must never block the current meter import.
        if first_day.year < today.year:
            if self._prior_months is None or self._prior_months[0] != today:
                try:
                    async with asyncio.timeout(10):
                        prior = await _consumption(client, today.year - 1)
                except (ClientError, TimeoutError, OSError, ValueError, UpdateFailed, ConfigEntryAuthFailed):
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
