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
    const = import_module(f"{package.__name__}.const")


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

    def __init__(self, *responses, backend=const.VEOLIA_URL):
        self.responses = list(responses)
        self.calls = []
        self.backend = backend

    def _next(self, method, url, kwargs):
        if kwargs.get("allow_redirects") is not False:
            raise AssertionError("Unexpected redirect policy")
        if kwargs.get("ssl") is not True or urlsplit(url).scheme != "https":
            raise AssertionError("TLS verification required")
        if method == "POST":
            if url != api.COGNITO_URL or "Authorization" in kwargs["headers"]:
                raise AssertionError("Unexpected authentication destination or headers")
        elif self.backend == const.COMMUNES_URL:
            if url != self.backend or set(kwargs) != {"params", "ssl", "allow_redirects"}:
                raise AssertionError("Unexpected directory request")
        elif not url.startswith(self.backend + "/") or "json" in kwargs:
            raise AssertionError("Unexpected resource request")
        self.calls.append((method, url, kwargs))
        if not self.responses:
            raise AssertionError("Unexpected HTTP request")
        return self.responses.pop(0)

    def post(self, url, **kwargs):
        return self._next("POST", url, kwargs)

    def get(self, url, **kwargs):
        return self._next("GET", url, kwargs)

    def detach(self):
        self.detached = True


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


def challenge(kind="SMS_MFA", **params):
    return Response(200, {
        "ChallengeName": kind, "Session": uuid4().hex, "ChallengeParameters": params,
    })


class TransportTests(unittest.IsolatedAsyncioTestCase):
    async def test_challenges_reuse_the_session_and_only_the_expected_response_field(self):
        for kind in ("EMAIL_OTP", "SMS_MFA", "EMAIL_MFA", "SMS_OTP", "SOFTWARE_TOKEN_MFA"):
            for params in ({"USERNAME": "alias", "USER_ID_FOR_SRP": "other"},
                           {"USER_ID_FOR_SRP": "alias"}, {}):
                with self.subTest(kind=kind, params=params):
                    prompt = challenge(kind, **params)
                    meter = client(prompt, *login())
                    with self.assertRaises(api.VerificationRequired):
                        await meter.connect("demo")
                    with self.assertRaises(api.VerificationRequired):
                        await meter.connect("demo")
                    self.assertEqual(len(meter.session.calls), 1)
                    await meter.respond("001234")
                    await meter.connect("demo")
                    self.assertTrue(meter.auth.verified)
                    self.assertIsNone(meter.auth.pending)
                    self.assertEqual(len(meter.session.calls), 4)
                    _, _, request = meter.session.calls[1]
                    self.assertTrue(request["headers"]["X-Amz-Target"].endswith(".RespondToAuthChallenge"))
                    self.assertEqual(request["json"]["Session"], prompt.body["Session"])
                    self.assertEqual(request["json"]["ChallengeName"], kind)
                    self.assertEqual(request["json"]["ChallengeResponses"], {
                        "USERNAME": "alias" if params else meter._username, kind + "_CODE": "001234",
                    })
                    self.assertNotIn(meter._password, repr(request))
                    with self.assertRaises(api.CodeExpired):
                        await meter.respond("001234")
                    meter.clear_credentials()

    async def test_unknown_and_malformed_challenges_fail_closed(self):
        for bad in (challenge("CUSTOM_CHALLENGE"), challenge("NEW_PASSWORD_REQUIRED"),
                    challenge(["SMS_MFA"]), Response(200, {"ChallengeName": "SMS_MFA"}),
                    Response(200, {**challenge().body, **login()[0].body})):
            meter = client(bad)
            with self.assertRaises(api.VerificationRequired):
                await meter.connect("demo")
            self.assertIsNone(meter.auth.pending)
            self.assertEqual(meter.auth.challenge_type, "unsupported")
            with self.assertRaises(api.CodeExpired):
                await meter.respond("001234")

    async def test_attempt_limit_expiry_and_private_errors(self):
        marker = uuid4().hex
        bad = Response(400, {"__type": "CodeMismatchException", "message": marker})
        meter = client(challenge(USERNAME=marker), bad, bad, bad)
        with self.assertRaises(api.VerificationRequired):
            await meter.connect("demo")
        for code in ("", "12 3456", "1234\n", "𝟭𝟮𝟯𝟰", "12345678901"):
            with self.assertRaises(api.CodeRejected):
                await meter.respond(code)
        self.assertEqual(len(meter.session.calls), 1)
        for error in (api.CodeRejected, api.CodeRejected, api.CodeExpired, api.CodeExpired):
            with self.assertRaises(error) as caught:
                await meter.respond("001234")
            self.assertNotIn(marker, repr(caught.exception) + repr(meter.auth))
        self.assertEqual(len(meter.session.calls), 4)
        self.assertIsNone(meter.auth.pending)
        meter = client(challenge())
        with self.assertRaises(api.VerificationRequired):
            await meter.connect("demo")
        with patch.object(api, "monotonic", return_value=meter.auth.pending.expires):
            with self.assertRaises(api.CodeExpired):
                await meter.respond("123456")

    async def test_no_replay_on_network_or_provider_errors(self):
        for response, error in (
            (Response(400, {"__type": "ExpiredCodeException"}), api.CodeExpired),
            (Response(400, {"__type": "NotAuthorizedException"}), api.CodeExpired),
            (Response(429), api.ApiError), (Response(302), api.ApiError),
            (Response(200, TimeoutError()), api.ApiError), (challenge(), api.VerificationRequired),
        ):
            meter = client(challenge(), response)
            with self.assertRaises(api.VerificationRequired):
                await meter.connect("demo")
            with self.assertRaises(error):
                await meter.respond("123456")
            self.assertIsNone(meter.auth.pending)
            self.assertFalse(meter.auth.access)
            self.assertFalse(meter.session.responses)

    async def test_refresh_with_and_without_rotation_and_explicit_rejection(self):
        first, rotated = uuid4().hex, uuid4().hex
        one, two = login(), login()
        one[0].body["AuthenticationResult"]["RefreshToken"] = first
        two[0].body["AuthenticationResult"]["RefreshToken"] = rotated
        refused = Response(400, {"__type": "NotAuthorizedException"})
        meter = client(*one, *two, *login(), refused, *login())
        for _ in range(4):
            meter.auth.invalidate_access()
            await meter.connect("demo")
        posts = [kw for method, _, kw in meter.session.calls if method == "POST"]
        self.assertEqual(len(posts), 5)
        for i, expected in enumerate((first, rotated, rotated), 1):
            self.assertTrue(posts[i]["headers"]["X-Amz-Target"].endswith(".GetTokensFromRefreshToken"))
            self.assertEqual(set(posts[i]["json"]), {"ClientId", "RefreshToken"})
            self.assertEqual(posts[i]["json"]["RefreshToken"], expected)
        self.assertEqual(posts[4]["json"]["AuthFlow"], "USER_PASSWORD_AUTH")
        self.assertFalse(meter.auth.refresh)
        self.assertTrue(meter.auth.refreshed)

    async def test_no_password_retry_on_refresh_throttle_or_transient_failure(self):
        malformed = login()[0]
        malformed.body["AuthenticationResult"]["RefreshToken"] = ["invalid"]
        for failure in (Response(429), Response(503), Response(200, TimeoutError()), Response(307),
                        malformed,
                        Response(400, {"__type": "NotAuthorizedException"}, retry="120"),
                        Response(400, {"__type": "TooManyRequestsException"})):
            meter = client(failure)
            meter.auth.refresh = uuid4().hex
            with self.assertRaises(api.ApiError):
                await meter.connect("demo")
            self.assertEqual(len(meter.session.calls), 1)
            self.assertTrue(meter.auth.refresh)
            meter.clear_credentials()

    async def test_refresh_reuse_or_provider_wait_does_not_trigger_password_login(self):
        meter = client(Response(400, {"__type": "RefreshTokenReuseException"}))
        meter.auth.refresh = uuid4().hex
        with self.assertRaises(api.InvalidCredentials):
            await meter.connect("demo")
        self.assertEqual(len(meter.session.calls), 1)
        meter.clear_credentials()
        meter = client(*login(), Response(401, retry="900"))
        await meter.connect("demo")
        with self.assertRaises(api.ApiError) as err:
            await meter.consumption(2026)
        self.assertEqual(err.exception.retry_after, 900)
        self.assertEqual(len(meter.session.calls), 4)
        meter.clear_credentials()

    async def test_default_and_regional_routes_survive_reconnect(self):
        national = client(*login())
        await national.connect("demo")
        default_id = national.session.calls[0][2]["json"]["ClientId"]
        self.assertEqual(default_id, api.PORTALS[const.DEFAULT_PORTAL].client_id)
        self.assertEqual(len(api.PORTALS), 14)
        self.assertEqual(len({p.client_id for p in api.PORTALS.values()}), 14)
        for host, portal in api.PORTALS.items():
            with self.subTest(host=host):
                backend = ("https://prd-ael-sirius-pmm-backend.istefr.fr"
                           if host == "www.ea-pm.fr" else const.VEOLIA_URL)
                session = Session(*login(), Response(401), *login(), Response(200, []),
                                  Response(204), backend=backend)
                meter = api.SubscriptionClient("test@example.invalid", uuid4().hex,
                                               session=session, portal=host)
                await meter.connect("demo")
                await meter.consumption(2026, 1)
                await meter.finance("invoices")
                self.assertEqual([opts["json"]["ClientId"] for method, _, opts in session.calls
                                  if method == "POST"], [portal.client_id] * 2)
                self.assertEqual(session.calls[-1][1], backend + "/documents-archive/abonnement/demo/factures")
                self.assertFalse(session.responses)
                meter.clear_credentials()

    async def test_dedicated_numbering_and_legacy_ids(self):
        national = api.PORTALS[const.DEFAULT_PORTAL]
        dinan = api.PORTALS["eaux-de-dinan.monespace.eau.veolia.fr"]
        pmm = api.PORTALS["www.ea-pm.fr"]
        self.assertEqual(national.unique_id("0001"), "0001")
        self.assertEqual(dinan.unique_id("0001"), "0001")
        self.assertNotEqual(pmm.unique_id("0001"), national.unique_id("0001"))
        for portal in (national, dinan, pmm):
            self.assertEqual(portal.subscription(portal.unique_id("0001")), "0001")
        with self.assertRaises(ValueError):
            national.subscription(pmm.unique_id("0001"))
        with self.assertRaises(ValueError):
            pmm.subscription("0001")
        with self.assertRaises(KeyError):
            api.SubscriptionClient("test@example.invalid", uuid4().hex,
                                   session=Session(), portal="unknown.invalid")

    async def test_anonymous_lookup_keeps_distinct_towns_and_portals(self):
        dinan = "eaux-de-dinan.monespace.eau.veolia.fr"
        row = {"code_postal": "01234", "libelle": "VILLE A", "type_commune": "REDIRIGE",
               "url_redirection": f"https://{dinan}?numero_commune=1"}
        session = Session(Response(200, [
            row, dict(row, numero_quartier=2), dict(row, libelle="VILLE B"),
            dict(row, url_redirection="https://www.ea-pm.fr/"),
            {"libelle": "VILLE C", "code_postal": "01234", "type_commune": "NON_REDIRIGE"},
            dict(row, type_commune="NON_DESSERVIE"),
        ]), backend=const.COMMUNES_URL)
        results = await api.search_communes(session, " 01234 ")
        self.assertEqual(len(results), 4)
        self.assertCountEqual(results.values(), [dinan, dinan, "www.ea-pm.fr", const.DEFAULT_PORTAL])
        self.assertEqual(session.calls[0][2]["params"], {"q": "01234"})
        self.assertEqual(len(session.calls), 1)

    async def test_unknown_destinations_do_not_fall_back_to_national(self):
        rows = [{"type_commune": "REDIRIGE", "code_postal": "12345", "libelle": "TEST",
                 "url_redirection": url} for url in (
            "https://eau.veolia.fr.example.invalid", "https://eau.veolia.fr@other.invalid",
            "https://unknown.invalid@eau.veolia.fr", "http://www.ea-pm.fr",
            "https://www.ea-pm.fr:444", "https://[", None,
        )]
        session = Session(Response(200, rows + [None, {}, dict(rows[0], type_commune="NON_REDIRIGE")]),
                          backend=const.COMMUNES_URL)
        self.assertEqual(await api.search_communes(session, "L’Haÿ-les-Roses"), {})
        self.assertEqual(len(session.calls), 1)

    async def test_directory_errors_and_query_privacy(self):
        session = Session(backend=const.COMMUNES_URL)
        for query in ("", "A", "1234", "user@example.invalid", "https://example.invalid", "X" * 81):
            with self.assertRaises(ValueError):
                await api.search_communes(session, query)
        self.assertFalse(session.calls)
        for response in (Response(302), Response(401), Response(429), Response(200, {}),
                         Response(200, b" " * 524289), Response(200, TimeoutError())):
            session = Session(response, backend=const.COMMUNES_URL)
            with self.assertRaises(api.ApiError) as caught:
                await api.search_communes(session, "Dinan")
            self.assertNotIn("Dinan", str(caught.exception))
            self.assertTrue(response.closed)
        session = Session(Response(204), backend=const.COMMUNES_URL)
        self.assertEqual(await api.search_communes(session, "Dinan"), {})

    async def test_optional_reads_are_scoped_and_never_fetch_documents(self):
        meter = client(*login(), Response(200, [{"cle_document": "not-a-path"}]),
                       Response(204), Response(204))
        await meter.connect("demo")
        await meter.finance("invoices")
        self.assertEqual(await meter.finance("periods"), [])
        self.assertEqual(await meter.finance("plan"), {"prelevements_echeancier": []})
        self.assertEqual([(m, url.removeprefix(const.VEOLIA_URL))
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

    async def test_only_a_missing_new_year_is_tolerated(self):
        meter = client(*login(), Response(404), *(Response(status) for status in (403, 429, 503)), Response(200, {}))
        await meter.connect("demo")
        self.assertEqual(await meter.consumption(2027, may_be_missing=True), [])
        for _ in range(4):
            with self.assertRaises(api.ApiError):
                await meter.consumption(2027, may_be_missing=True)
        self.assertFalse(meter.session.responses)

    async def test_debug_and_errors_exclude_sensitive_fields(self):
        marker = uuid4().hex
        meter = client(*login(), Response(503, {"message": marker}))
        with self.assertNoLogs(api.__name__, level="DEBUG"):
            await meter.connect("demo")
            with self.assertRaises(api.ApiError) as caught:
                await meter.consumption(2026)
        text = repr(meter) + repr(meter.account_data) + str(caught.exception)
        for private in (meter._username, meter._password, meter.auth.access, meter.account_data.numero_compteur,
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
        self.assertTrue(first.auth.access != second.auth.access)
        self.assertEqual(second.account_data.id_abonnement, "other")
        with self.assertRaises(api.ApiError):
            await first.connect("other")
        first.clear_credentials()
        self.assertFalse(first.auth.access or first._username or first._password)
        self.assertTrue(bool(second.auth.access))

    async def test_only_refresh_and_access_held_in_memory_until_unload(self):
        responses = login()
        marker = uuid4().hex
        refresh = uuid4().hex
        responses[0].body["AuthenticationResult"].update(
            IdToken=marker, RefreshToken=refresh, NewDeviceMetadata={"DeviceKey": marker}
        )
        meter = client(*responses)
        await meter.connect("demo")
        self.assertFalse(marker in repr(vars(meter)))
        self.assertTrue(meter.auth.device_offered)
        self.assertFalse(hasattr(meter.auth, "id_token"))
        self.assertEqual(meter.auth.refresh, refresh)
        self.assertNotIn(refresh, repr(vars(meter)))
        meter.clear_credentials()
        self.assertFalse(meter.auth.refresh or meter.auth.access or meter.auth.timer)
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
            self.assertFalse(meter.auth.access)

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
