"""Read-only Veolia client. One instance per subscription, no shared auth state."""

import asyncio
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, date, datetime
from email.utils import parsedate_to_datetime
import json
from math import ceil
import re
from time import monotonic
from typing import Any, Literal
from urllib.parse import quote

from aiohttp import ClientError, ClientResponse, ClientSession

from .const import COGNITO_URL, COMMUNES_URL, DEFAULT_PORTAL
from .models import subscriptions
from .portals import PORTALS, commune_choices, search_term


@dataclass(frozen=True, slots=True, repr=False)
class Contract:
    """Only keep fields needed to identify the meter and query readings."""

    id_abonnement: str
    numero_compteur: str
    numero_pds: str
    date_debut_abonnement: str


class ChooseSubscription(Exception):
    """Stop discovery before loading any meter's billing details."""

    def __init__(self, choices):
        super().__init__("Subscription selection required")
        self.choices = tuple(choices)


class InvalidCredentials(Exception):
    """Credentials were rejected, not merely a session or request."""


class ApiError(Exception):
    """A safe message for Home Assistant, optionally with a delay in seconds."""

    def __init__(self, message: str, retry_after: int | None = None):
        super().__init__(message)
        self.retry_after = retry_after


class _ExpiredSession(Exception):
    """A protected GET returned 401."""


def _retry_after(value: str | None) -> int | None:
    """Accept HTTP delta-seconds and absolute dates, never an immediate loop."""
    if not value:
        return None
    value = value.strip()
    try:
        if value.isascii() and value.isdigit():
            return min(86400, max(1, int(value)))
        deadline = parsedate_to_datetime(value)
        if deadline.tzinfo is None:
            return None
        return min(86400, max(1, ceil((deadline - datetime.now(UTC)).total_seconds())))
    except (ValueError, TypeError, OverflowError):
        return None


async def _read_json(response: ClientResponse, *, limit: int = 2_097_152) -> Any:
    """Bound the decoded payload even when the response is compressed or chunked."""
    data = bytearray()
    async for chunk in response.content.iter_chunked(16384):
        if len(data) + len(chunk) > limit:
            raise ApiError("Réponse Veolia trop volumineuse")
        data.extend(chunk)
    try:
        return json.loads(data)
    except (ValueError, RecursionError):
        raise ApiError("Réponse Veolia illisible") from None


async def _check_error(response: ClientResponse, *, login: bool) -> None:
    """Never include the URL, request, provider message or response body in errors."""
    status = response.status
    if status == 200:
        return
    if status == 401 and not login:
        raise _ExpiredSession
    delay = _retry_after(response.headers.get("Retry-After"))
    if status == 429:
        raise ApiError("Limite de requêtes Veolia atteinte", delay or 300)
    if login and status in (400, 401, 403):
        body = await _read_json(response, limit=65536)
        if isinstance(body, dict):
            code = str(body.get("__type", "")).rsplit("#", 1)[-1]
            # Cognito also uses NotAuthorizedException for temporary lockouts.
            message = str(body.get("message", "")).casefold().rstrip(".")
            if code in {"TooManyRequestsException", "LimitExceededException"} or (
                code == "NotAuthorizedException" and "attempts exceeded" in message
            ):
                raise ApiError("Limite de connexions Veolia atteinte", delay or 300)
            if code == "UserNotFoundException" or (
                code == "NotAuthorizedException" and message == "incorrect username or password"
            ):
                raise InvalidCredentials("Connexion Veolia refusée")
    raise ApiError(f"Service Veolia indisponible (HTTP {status})", delay)


async def search_communes(session: ClientSession, query: str) -> dict[str, str]:
    """Anonymous directory search; use a session separate from subscription reads."""
    term = search_term(query)
    try:
        async with asyncio.timeout(10):
            async with session.get(
                COMMUNES_URL, params={"q": term}, allow_redirects=False, ssl=True,
            ) as response:
                if response.status == 204:
                    return {}
                if response.status != 200:
                    raise ApiError("Annuaire Veolia indisponible")
                return commune_choices(await _read_json(response, limit=524288))
    except (ClientError, TimeoutError, OSError, ValueError):
        raise ApiError("Recherche de commune impossible") from None


class SubscriptionClient:
    """Keep the short-lived access token private to this entry."""

    def __init__(
        self, username: str, password: str, *, session: ClientSession, portal: str = DEFAULT_PORTAL
    ) -> None:
        self._portal = PORTALS[portal]
        self._username = username
        self._password = password
        self.session = session
        self._access = ""
        self._expires = 0.0
        self._expiry_timer: asyncio.TimerHandle | None = None
        self._reconnected = False
        self._selected: str | None = None
        self._contract: Contract | None = None

    @property
    def account_data(self) -> Contract:
        if self._contract is None:
            raise ApiError("Abonnement Veolia non vérifié")
        return self._contract

    def _invalidate(self) -> None:
        if self._expiry_timer is not None:
            self._expiry_timer.cancel()
            self._expiry_timer = None
        self._access = ""
        self._expires = 0.0

    def clear_credentials(self) -> None:
        """Release credential references on unload or after a config flow."""
        self._invalidate()
        self._username = self._password = ""

    async def _authenticate(self) -> None:
        self._invalidate()
        if not self._username or not self._password or "@" not in self._username:
            raise InvalidCredentials("Identifiants Veolia invalides")
        started = monotonic()
        async with self.session.post(
            COGNITO_URL,
            json={
                "ClientId": self._portal.client_id,
                "AuthFlow": "USER_PASSWORD_AUTH",
                "AuthParameters": {"USERNAME": self._username, "PASSWORD": self._password},
            },
            allow_redirects=False,
            ssl=True,
            headers={
                "Content-Type": "application/x-amz-json-1.1",
                "X-Amz-Target": "AWSCognitoIdentityProviderService.InitiateAuth",
            },
        ) as response:
            await _check_error(response, login=True)
            body = await _read_json(response, limit=65536)
        if not isinstance(body, dict):
            raise ApiError("Réponse de connexion Veolia invalide")
        if "ChallengeName" in body:
            raise ApiError("Vérification requise sur le portail Veolia")
        result = body.get("AuthenticationResult")
        if not isinstance(result, dict):
            raise ApiError("Connexion Veolia incomplète")
        access = result.get("AccessToken")
        duration = result.get("ExpiresIn")
        if (
            not isinstance(access, str)
            or not re.fullmatch(r"[a-zA-Z0-9._~+/-]{1,16384}={0,2}", access)
            or type(duration) is not int
            or not 0 < duration <= 86400
            or str(result.get("TokenType", "Bearer")).casefold() != "bearer"
        ):
            raise ApiError("Session Veolia invalide")
        # Do not keep ID/refresh tokens. Renew a little before server expiry.
        self._expires = started + duration - min(30, duration / 10)
        remaining = self._expires - monotonic()
        if remaining <= 0:
            raise ApiError("Session Veolia expirée")
        self._access = access
        self._expiry_timer = asyncio.get_running_loop().call_later(remaining, self._invalidate)

    async def _get_json(
        self, path: str, params: Mapping[str, str] | None = None, *, archive: bool = False,
        optional: bool = False,
    ):
        if not self._access or monotonic() >= self._expires:
            raise _ExpiredSession
        async with self.session.get(
            f"{self._portal.backend}/{path}", params=params, allow_redirects=False, ssl=True,
            headers={"Authorization": f"Bearer {self._access}"},
        ) as response:
            if optional and response.status == 204:
                return {"prelevements_echeancier": []} if path.endswith("/mensualisation/plan") else []
            if params is not None and (
                response.status == 204 or (archive and response.status == 404)
            ):
                return []  # Missing data is not zero consumption.
            await _check_error(response, login=False)
            return await _read_json(response)

    async def _get_contract(self) -> Contract:
        choices = subscriptions(await self._get_json("espace-client?type-front=WEB_ORDINATEUR"))
        if not choices:
            raise ApiError("Aucun compteur Veolia exploitable")
        if self._selected is None and len(choices) > 1:
            raise ChooseSubscription(choices)
        key = self._selected if self._selected is not None else next(iter(choices))
        if key not in choices:
            raise ApiError("Abonnement absent de ce compte")
        self._selected = key
        billing = await self._get_json(f"abonnements/{quote(key, safe='')}/facturation")
        point = billing.get("numero_pds")
        start = billing.get("date_debut_abonnement")
        meter = choices[key][2]
        if (
            not isinstance(start, str) or not 10 <= len(start) <= 64
            or not start.isprintable()
            or any(type(v) not in (str, int) or not v or len(str(v)) > 128
                   or not str(v).isprintable() for v in (point, meter))
        ):
            raise ApiError("Contrat Veolia incomplet")
        date.fromisoformat(start[:10])
        return Contract(key, str(meter), str(point), start)

    def _allow_reconnect(self) -> None:
        self._invalidate()
        if self._reconnected:
            raise ApiError("Session Veolia refusée après reconnexion")
        self._reconnected = True

    async def connect(self, selected: str | None) -> None:
        """Start a sync. A cached token never exempts the contract check."""
        if self._selected is not None and selected != self._selected:
            raise ApiError("Changement d’abonnement refusé")
        self._selected = selected
        self._reconnected = False
        self._contract = None
        self._contract = await self._verify()

    async def _verify(self) -> Contract:
        try:
            async with asyncio.timeout(35):
                while True:
                    if not self._access or monotonic() >= self._expires:
                        await self._authenticate()
                    try:
                        return await self._get_contract()
                    except _ExpiredSession:
                        self._allow_reconnect()
        except (ClientError, TimeoutError, OSError):
            raise ApiError("Connexion à Veolia impossible") from None
        except (ValueError, KeyError, TypeError, IndexError, AttributeError, OverflowError):
            raise ApiError("Réponse du compte Veolia incomplète") from None

    async def consumption(self, year: int, month: int | None = None) -> list[dict[str, Any]]:
        """Retry only the failed period, keeping its subscription and service point."""
        account = self.account_data
        key = str(account.id_abonnement)
        period = "mensuelles" if month is None else "journalieres"
        path = f"consommations/{quote(key, safe='')}/{period}"
        params = {
            "annee": str(year),
            "numero-pds": str(account.numero_pds),
            "date-debut-abonnement": str(account.date_debut_abonnement),
        }
        if month is not None:
            params["mois"] = str(month)
        rows = await self._protected_read(path, params, archive=month is not None)
        if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
            raise ApiError("Format des relevés Veolia inattendu")
        return rows

    async def finance(self, resource: Literal["invoices", "periods", "plan"]) -> Any:
        """Fetch only metadata, billed readings or the schedule for this contract."""
        key = quote(self.account_data.id_abonnement, safe="")
        paths = {
            "invoices": f"documents-archive/abonnement/{key}/factures",
            "periods": f"consommations/facturation/{key}",
            "plan": f"abonnements/{key}/facturation/mensualisation/plan",
        }
        return await self._protected_read(paths[resource], optional=True)

    async def _protected_read(
        self, path: str, params: Mapping[str, str] | None = None, *,
        archive: bool = False, optional: bool = False,
    ) -> Any:
        """Share the single reconnect budget across all reads in a sync."""
        account = self.account_data
        while True:
            try:
                return await self._get_json(path, params, archive=archive, optional=optional)
            except _ExpiredSession:
                self._contract = None
                self._allow_reconnect()
                if await self._verify() != account:
                    self._invalidate()
                    raise ApiError("Contrat Veolia modifié pendant la synchronisation")
                self._contract = account
            except (ClientError, TimeoutError, OSError, ValueError):
                raise ApiError("Téléchargement des relevés Veolia impossible") from None
