"""Exercise the independent client without Home Assistant or network traffic."""

import asyncio
from datetime import UTC, datetime, timedelta
from email.utils import format_datetime
from importlib import import_module
import json
from pathlib import Path
import sys
from types import ModuleType
import unittest
from unittest.mock import patch
from urllib.parse import urlsplit
from uuid import uuid4

from aiohttp import ClientConnectionError

# Load the API and its relative imports without running Home Assistant setup.
package = ModuleType("veolia_transport_test")
package.__path__ = [str(Path(__file__).resolve().parents[1] / "custom_components/veolia_compteur")]
with patch.dict(sys.modules, {package.__name__: package}):
    api = import_module(f"{package.__name__}.api")


class Response:
    def __init__(self, status, body=None, retry=None):
        self.status = status
        self.body = body
        self.headers = {"Retry-After": retry} if retry is not None else {}
        self.closed = False
        self.content = self

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        self.closed = True

    async def iter_chunked(self, size):
        if isinstance(self.body, BaseException):
            raise self.body
        raw = self.body if isinstance(self.body, bytes) else json.dumps(self.body).encode()
        for start in range(0, len(raw), size):
            yield raw[start:start + size]


class Session:
    """A finite script: an unexpected extra request always fails the test."""

    def __init__(self, *responses):
        self.responses = list(responses)
        self.calls = []

    def _next(self, method, url, kwargs):
        if kwargs.get("allow_redirects") is not False:
            raise AssertionError("Unexpected redirect policy")
        if kwargs.get("ssl") is not True or urlsplit(url).scheme != "https":
            raise AssertionError("TLS verification required")
        if method == "POST":
            if url != api.COGNITO_URL or "Authorization" in kwargs["headers"]:
                raise AssertionError("Unexpected authentication destination or headers")
        elif not url.startswith(api.VEOLIA_URL + "/") or "json" in kwargs:
            raise AssertionError("Unexpected resource request")
        self.calls.append((method, url, kwargs))
        if not self.responses:
            raise AssertionError("Unexpected HTTP request")
        return self.responses.pop(0)

    def post(self, url, **kwargs):
        return self._next("POST", url, kwargs)

    def get(self, url, **kwargs):
        return self._next("GET", url, kwargs)


def account(*keys):
    contracts = [{"id_abonnement": key, "numero_compteur": "meter-" + key} for key in keys]
    return Response(200, {"contacts": [{"id_contact": 1, "tiers": [
        {"id": 2, "abonnements": contracts}
    ]}]})


def login(point="A"):
    return [
        Response(200, {"AuthenticationResult": {"AccessToken": uuid4().hex, "ExpiresIn": 60}}),
        account("other", "demo"),
        Response(200, {"numero_pds": point, "date_debut_abonnement": "2025-01-15"}),
    ]


def client(*responses):
    return api.SubscriptionClient(
        "example@example.invalid", uuid4().hex,
        session=Session(*responses),
    )


class TransportTests(unittest.IsolatedAsyncioTestCase):
    async def test_optional_reads_are_scoped_and_never_fetch_documents(self):
        meter = client(*login(), Response(200, [{"cle_document": "not-a-path"}]),
                       Response(204), Response(204))
        await meter.connect("demo")
        await meter.finance("invoices")
        self.assertEqual(await meter.finance("periods"), [])
        self.assertEqual(await meter.finance("plan"), {"prelevements_echeancier": []})
        self.assertEqual([(m, url.removeprefix(api.VEOLIA_URL))
                          for m, url, _ in meter.session.calls[3:]], [
            ("GET", "/documents-archive/abonnement/demo/factures"),
            ("GET", "/consommations/facturation/demo"),
            ("GET", "/abonnements/demo/facturation/mensualisation/plan"),
        ])

    async def test_finance_shares_consumption_reconnect_limit(self):
        meter = client(*login(), Response(401), *login(), Response(200, []), Response(401))
        await meter.connect("demo")
        await meter.consumption(2025)
        with self.assertRaises(api.ApiError):
            await meter.finance("plan")
        self.assertEqual(sum(m == "POST" for m, _, _ in meter.session.calls), 2)

    async def test_finance_rejects_contract_change_and_respects_retry(self):
        meter = client(*login(), Response(401), *login("another"))
        await meter.connect("demo")
        with self.assertRaises(api.ApiError):
            await meter.finance("invoices")
        meter = client(*login(), Response(429, retry="420"))
        await meter.connect("demo")
        with self.assertRaises(api.ApiError) as caught:
            await meter.finance("periods")
        self.assertEqual(caught.exception.retry_after, 420)

    async def test_only_confirmed_credentials_require_user_action(self):
        for error in (
            {"__type": "UserNotFoundException"},
            {"__type": "provider#NotAuthorizedException",
             "message": "Incorrect username or password."},
        ):
            response = Response(400, error)
            with self.assertRaises(api.InvalidCredentials):
                await client(response).connect("demo")
            self.assertTrue(response.closed)

    async def test_transient_auth_failures(self):
        for response in (
            Response(503, {"message": "maintenance"}),
            Response(401, {}),
            Response(400, {"__type": "NotAuthorizedException"}),
            Response(200, {}),
            Response(200, {"AuthenticationResult": {"ExpiresIn": 60}}),
            Response(200, {"AuthenticationResult": {"AccessToken": ["unexpected"]}}),
            Response(200, ValueError()),
            Response(200, ClientConnectionError()),
            Response(200, TimeoutError()),
        ):
            with self.subTest(status=response.status), self.assertRaises(api.ApiError):
                await client(response).connect("demo")

    async def test_temporary_lockout_is_not_invalid_auth(self):
        for code in ("TooManyRequestsException", "NotAuthorizedException"):
            error = {"__type": code, "message": "Password attempts exceeded"}
            with self.assertRaises(api.ApiError) as caught:
                await client(Response(400, error)).connect("demo")
            self.assertEqual(caught.exception.retry_after, 300)

    async def test_login_and_account_rate_limits(self):
        for steps in ([], login()[:1], login()[:2]):
            response = Response(429, retry="123")
            with self.assertRaises(api.ApiError) as caught:
                await client(*steps, response).connect("demo")
            self.assertEqual(caught.exception.retry_after, 123)
            self.assertTrue(response.closed)

    async def test_read_retry_after_date_and_fallback(self):
        later = format_datetime(datetime.now(UTC) + timedelta(minutes=10), usegmt=True)
        meter = client(*login(), Response(429, retry=later))
        await meter.connect("demo")
        with self.assertRaises(api.ApiError) as caught:
            await meter.consumption(2026, 2)
        self.assertAlmostEqual(caught.exception.retry_after, 600, delta=2)
        for header, expected in (("bad", 300), (None, 300), ("0", 1), ("9999999", 86400)):
            meter = client(*login(), Response(429, retry=header))
            await meter.connect("demo")
            with self.assertRaises(api.ApiError) as caught:
                await meter.consumption(2026)
            self.assertEqual(caught.exception.retry_after, expected)

    async def test_renew_only_failed_period(self):
        rows = [{"date_releve": "2026-02-01"}]
        meter = client(*login(), Response(200, []), Response(401), *login(), Response(200, rows))
        await meter.connect("demo")
        await meter.consumption(2026)
        self.assertEqual(await meter.consumption(2026, 2), rows)
        reads = [(url, kw) for _, url, kw in meter.session.calls if "/consommations/" in url]
        self.assertEqual(len(reads), 3)
        self.assertTrue(reads[1][0].endswith("/demo/journalieres"))
        self.assertEqual(reads[1][0], reads[2][0])
        self.assertEqual(reads[1][1]["params"], reads[2][1]["params"])
        self.assertEqual(reads[1][1]["params"]["mois"], "2")
        self.assertTrue(reads[1][1]["headers"] != reads[2][1]["headers"])

    async def test_one_reconnect_budget_for_whole_sync(self):
        for steps in (
            [*login()[:1], Response(401), *login()],
            [*login()[:2], Response(401), *login()],
            [*login(), Response(401), *login()],
        ):
            meter = client(*steps, Response(401))
            await meter.connect("demo")
            with self.assertRaises(api.ApiError):
                await meter.consumption(2026)
            self.assertEqual(sum(m == "POST" for m, _, _ in meter.session.calls), 2)

    async def test_renewal_refuses_another_binding(self):
        for steps in (login("B"), [login()[0], account("other")]):
            meter = client(*login(), Response(401), *steps)
            await meter.connect("demo")
            with self.assertRaises(api.ApiError):
                await meter.consumption(2026)
            self.assertFalse(meter.session.responses)

    async def test_discovery_does_not_read_arbitrary_contract(self):
        meter = client(*login()[:2])
        with self.assertRaises(api.ChooseSubscription) as caught:
            await meter.connect(None)
        self.assertEqual(caught.exception.choices, ("other", "demo"))

    async def test_archive_gaps_are_not_zeros(self):
        meter = client(*login(), Response(404), Response(204), Response(404), Response(200, {}))
        await meter.connect("demo")
        self.assertEqual(await meter.consumption(2026, 1), [])
        self.assertEqual(await meter.consumption(2026), [])
        for _ in range(2):
            with self.assertRaises(api.ApiError):
                await meter.consumption(2026)

    async def test_debug_and_errors_exclude_sensitive_fields(self):
        marker = uuid4().hex
        meter = client(*login(), Response(503, {"message": marker}))
        with self.assertNoLogs(api.__name__, level="DEBUG"):
            await meter.connect("demo")
            with self.assertRaises(api.ApiError) as caught:
                await meter.consumption(2026)
        text = repr(meter) + repr(meter.account_data) + str(caught.exception)
        for private in (meter._username, meter._password, meter._access, meter.account_data.numero_compteur,
                        marker, "/abonnements/", "/consommations/"):
            self.assertFalse(private in text, "Sensitive field in diagnostic text")

    async def test_reuse_checks_contract_and_expiry(self):
        meter = client(*login(), *login()[1:], *login())
        with patch.object(api, "monotonic", return_value=100):
            await meter.connect("demo")
        with patch.object(api, "monotonic", return_value=110):
            await meter.connect("demo")
        with patch.object(api, "monotonic", return_value=161):
            await meter.connect("demo")
        self.assertEqual([m for m, _, _ in meter.session.calls],
                         ["POST", "GET", "GET", "GET", "GET", "POST", "GET", "GET"])

    async def test_cached_session_does_not_override_missing_contract(self):
        meter = client(*login(), account("other"))
        await meter.connect("demo")
        with self.assertRaises(api.ApiError):
            await meter.connect("demo")
        with self.assertRaises(api.ApiError):
            await meter.consumption(2026)

    async def test_per_meter_isolation_and_unload(self):
        first, second = client(*login()), client(*login("B"))
        await asyncio.gather(first.connect("demo"), second.connect("other"))
        self.assertTrue(first._access != second._access)
        self.assertEqual(second.account_data.id_abonnement, "other")
        with self.assertRaises(api.ApiError):
            await first.connect("other")
        first.clear_credentials()
        self.assertFalse(first._access or first._username or first._password)
        self.assertTrue(bool(second._access))

    async def test_no_other_tokens_kept(self):
        responses = login()
        marker = uuid4().hex
        responses[0].body["AuthenticationResult"].update(IdToken=marker, RefreshToken=marker)
        meter = client(*responses)
        await meter.connect("demo")
        self.assertFalse(marker in repr(vars(meter)))
        self.assertTrue(responses[0].closed)

    async def test_reject_unsafe_or_incomplete_sessions(self):
        for body in (
            {"ChallengeName": "SMS_MFA"},
            {"AuthenticationResult": {"AccessToken": "bad\r\nheader", "ExpiresIn": 60}},
            {"AuthenticationResult": {"AccessToken": "demo", "ExpiresIn": -1}},
            {"AuthenticationResult": {"AccessToken": "demo", "ExpiresIn": True}},
            {"AuthenticationResult": {"AccessToken": "demo", "ExpiresIn": 60, "TokenType": "other"}},
            b"broken json", b" " * 65537,
        ):
            response = Response(200, body)
            meter = client(response)
            with self.assertRaises(api.ApiError):
                await meter.connect("demo")
            self.assertTrue(response.closed)
            self.assertFalse(meter._access)

    async def test_redirects_and_oversized_readings(self):
        with self.assertRaises(api.ApiError):
            await client(Response(307)).connect("demo")
        for response in (Response(302), Response(200, b" " * 2_097_153)):
            meter = client(*login(), response)
            await meter.connect("demo")
            with self.assertRaises(api.ApiError):
                await meter.consumption(2026)
            self.assertTrue(response.closed)

    async def test_cancellation_propagates(self):
        response = Response(200, asyncio.CancelledError())
        with self.assertRaises(asyncio.CancelledError):
            await client(login()[0], response).connect("demo")
        self.assertTrue(response.closed)
