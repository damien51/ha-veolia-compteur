"""Real Home Assistant + this integration + the card, fed by a simulated Veolia. Fictional data only.

Started by demo.sh. Only Veolia's HTTP transport is replaced: config flow, coordinator,
Recorder, frontend and dashboards are the real ones.
"""

import asyncio
from datetime import date, timedelta
import json
import logging
import os
from pathlib import Path
import random
import sys
from unittest.mock import patch
from urllib.parse import urlsplit

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO))

import aiohttp  # noqa: E402

from homeassistant import bootstrap, loader  # noqa: E402
from homeassistant.components.http.config import async_get_and_load_store  # noqa: E402
from homeassistant.core import HomeAssistant  # noqa: E402

DEMO = Path(os.environ["DEMO_DIR"])
CARD = Path(os.environ["CARD_DIR"]) / "dist"
PORT = int(os.environ["DEMO_PORT"])
CONFIG = DEMO / "config"
SESSION = DEMO / "session.json"
OUTAGE = DEMO / "outage"  # while this file exists, Veolia answers 503
URL = f"http://127.0.0.1:{PORT}"
CLIENT_ID = f"{URL}/"

TODAY = date.today()


def month(offset):
    """First day of the month, `offset` months from now."""
    n = TODAY.year * 12 + TODAY.month - 1 + offset
    return date(n // 12, n % 12 + 1, 1)


# The same seed gives the same readings for a given day. Veolia publishes with a two-day delay.
START = month(-21)
rng = random.Random(4)
LITRES = {}
for _n in range((TODAY - START).days - 1):
    _day = START + timedelta(days=_n)
    LITRES[_day] = round(rng.gauss(330 if _day.weekday() < 5 else 430, 45))
INVOICES = [(month(-21), month(-15)), (month(-15), month(-9)), (month(-9), month(-3))]


def index(day):
    return round(412 + sum(v for d, v in LITRES.items() if d <= day) / 1000, 3)


def cubic_metres(start, end):
    return round(sum(v for d, v in LITRES.items() if start <= d < end) / 1000)


class Response:
    def __init__(self, body, status=200):
        self.status, self.headers, self.content = status, {}, self
        self._body = json.dumps(body).encode()

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        pass

    async def iter_chunked(self, size):
        yield self._body


class Veolia:
    """The endpoints the integration calls. An unknown one fails loudly: add it here."""

    def post(self, url, **kwargs):
        if OUTAGE.exists():
            return Response({}, 503)
        return Response({"AuthenticationResult": {"AccessToken": "simulated", "ExpiresIn": 3600}})

    def get(self, url, *, params=None, **kwargs):
        if OUTAGE.exists():
            return Response({}, 503)
        path = urlsplit(url).path.lstrip("/")
        if path == "espace-client":
            return Response({"contacts": [{"id_contact": 1, "tiers": [
                {"id": 2, "abonnements": [{"id_abonnement": "90001", "numero_compteur": "METER"}]}]}]})
        if path == "abonnements/90001/facturation":
            return Response({"numero_pds": "PDS", "date_debut_abonnement": START.isoformat()})
        if path.endswith("journalieres"):
            wanted = int(params["annee"]), int(params["mois"])
            return Response([
                {"date_releve": d.isoformat(), "consommation": {"litre": v},
                 "index": {"m3": index(d)}, "fiabilite_index": "M"}
                for d, v in LITRES.items() if (d.year, d.month) == wanted])
        if path.endswith("mensuelles"):
            year, totals = int(params["annee"]), {}
            for d, v in LITRES.items():
                if d.year == year:
                    totals[d.month] = totals.get(d.month, 0) + v
            return Response([{"annee": year, "mois": m, "consommation": {"m3": v / 1000}}
                             for m, v in totals.items()])
        if path.endswith("/factures"):
            return Response([
                {"code_document": "CFAEAU", "cle_document": f"F{i}",
                 "date_emission": (end + timedelta(days=3)).isoformat(),
                 "montant_facture_ttc": round(cubic_metres(start, end) * 4.18 + 36.5, 2),
                 "date_facturation_precedente": start.isoformat(), "date_facturation": end.isoformat()}
                for i, (start, end) in enumerate(INVOICES)])
        if path == "consommations/facturation/90001":
            return Response([
                {"date_facturation": end.isoformat(), "date_facturation_precedente": start.isoformat(),
                 "volume_facture_eau": {"m3": cubic_metres(start, end)}, "index_facture": int(index(end))}
                for start, end in INVOICES])
        if path.endswith("/plan"):
            due = [month(n).replace(day=8) for n in range(-6, 4)]
            return Response({"prelevements_echeancier": [
                {"date": d.isoformat(), "montant": 52, "etat_prelevement": "paid" if d <= TODAY else ""}
                for d in due]})
        raise AssertionError(f"Endpoint not simulated: {path}")

    def detach(self):
        pass


def card(**options):
    return {"type": "custom:veolia-compteur-card", **options}


def views():
    panels = {
        "jour": card(period="day", theme="light"),
        "semaine": card(period="week", theme="light"),
        "mois": card(period="month", unit="€", theme="light"),
        "annee": card(period="year", theme="light"),
        "finances": card(period="finances", theme="light"),
        "compact": card(period="month", theme="light", compact=True),
        "sombre": card(period="day", theme="dark"),
        "discret": card(period="week", theme="light", privacy=True),
    }
    result = [{"title": k, "path": k, "type": "panel", "cards": [v]} for k, v in panels.items()]
    # An ordinary dashboard: neighbours for size comparisons, a long page for scroll bugs.
    text = {"type": "markdown", "content": "Carte voisine\n\n" + "Du texte pour remplir. " * 40}
    result.append({"title": "maison", "path": "maison", "cards": [
        {"type": "entities", "title": "Voisine", "entities": ["sun.sun"]},
        text, text, card(theme="home-assistant", compact=True), text, card(theme="home-assistant"), text]})
    return result


async def first_setup():
    """What a person does once: account, integration, tariff, invoices, dashboard."""
    async with aiohttp.ClientSession() as http:
        headers = {}

        async def call(path, body=None, **kwargs):
            method = "GET" if body is None and not kwargs else "POST"
            async with http.request(method, URL + path, json=body, headers=headers, **kwargs) as r:
                r.raise_for_status()
                return await r.json()

        user = await call("/api/onboarding/users", {
            "client_id": CLIENT_ID, "name": "Démo", "username": "demo", "password": "demo-demo", "language": "fr"})
        token = await call("/auth/token", data={
            "client_id": CLIENT_ID, "grant_type": "authorization_code", "code": user["auth_code"]})
        headers["Authorization"] = f"Bearer {token['access_token']}"
        await call("/api/onboarding/core_config", {})
        await call("/api/onboarding/analytics", {})
        await call("/api/onboarding/integration", {"client_id": CLIENT_ID, "redirect_uri": CLIENT_ID})

        flow = "/api/config/config_entries/flow"
        step = await call(flow, {"handler": "veolia_compteur"})
        step = await call(f"{flow}/{step['flow_id']}", {"next_step_id": "portal"})
        step = await call(f"{flow}/{step['flow_id']}", {
            "portal": "eau.veolia.fr", "email": "example@example.invalid", "password": "not-a-real-password"})
        if step["type"] != "create_entry":
            raise RuntimeError(f"Config flow: {step}")
        entry = step["result"]["entry_id"]
        flow = "/api/config/config_entries/options/flow"
        for name, data in (
            ("settings", {"interval_hours": "24", "delay_limit": 4, "price_per_m3": 4.18, "annual_fee": 73}),
            ("finances", {"finances": True, "auto_forecast_price": False}),
        ):
            step = await call(flow, {"handler": entry})
            step = await call(f"{flow}/{step['flow_id']}", {"next_step_id": name})
            step = await call(f"{flow}/{step['flow_id']}", data)
            if step["type"] != "create_entry":
                raise RuntimeError(f"Options {name}: {step}")
            await asyncio.sleep(2)  # the entry reloads

        async with http.ws_connect(f"{URL}/api/websocket") as ws:
            await ws.receive_json()
            await ws.send_json({"type": "auth", "access_token": token["access_token"]})
            await ws.receive_json()
            number = 0

            async def command(**message):
                nonlocal number
                number += 1
                await ws.send_json({"id": number, **message})
                while (reply := await ws.receive_json()).get("id") != number:
                    pass
                if not reply["success"]:
                    raise RuntimeError(f"{message['type']}: {reply['error']}")
                return reply["result"]

            long_lived = await command(type="auth/long_lived_access_token", client_name="driver", lifespan=365)
            await command(type="lovelace/resources/create", res_type="module",
                          url="/local/ha-veolia-compteur-card.js")
            await command(type="lovelace/dashboards/create", url_path="eau-demo", title="Eau",
                          icon="mdi:water", mode="storage")
            await command(type="lovelace/config/save", url_path="eau-demo", config={"views": views()})
    SESSION.write_text(json.dumps({"url": URL, "client_id": CLIENT_ID, "token": long_lived, "entry_id": entry}))


async def main():
    CONFIG.mkdir(parents=True, exist_ok=True)
    www = CONFIG / "www"
    www.unlink(missing_ok=True)
    www.symlink_to(CARD, target_is_directory=True)  # edits to the card show on the next page load
    hass = HomeAssistant(str(CONFIG))
    loader.async_setup(hass)
    config = {
        "homeassistant": {"time_zone": "Europe/Paris", "country": "FR", "language": "fr",
                          "currency": "EUR", "name": "Démonstration"},
        "http": {"server_port": PORT, "server_host": "127.0.0.1"},
        "recorder": {"commit_interval": 0},
        **{name: {} for name in ("frontend", "config", "energy", "history", "lovelace", "sun")},
    }
    coordinator = "custom_components.veolia_compteur.coordinator"
    # No five-minute wait between two presses of the refresh button. The delay after a failure stays real.
    with (patch(f"{coordinator}.async_create_clientsession", lambda *a, **k: Veolia()),
          patch(f"{coordinator}.MANUAL_COOLDOWN", 0)):
        if await bootstrap.async_from_config_dict(config, hass) is None:
            raise SystemExit("Home Assistant did not start")
        await hass.async_start()
        store = await async_get_and_load_store(hass)
        if store.pending is not None:
            # Otherwise a dialog covers every page, and the port is reverted after five minutes.
            await store.async_promote_pending()
        if not SESSION.exists():
            await first_setup()
        print("READY", URL, flush=True)
        await hass.async_block_till_done()
        await asyncio.Event().wait()


logging.basicConfig(level=os.environ.get("DEMO_LOG", "WARNING"),
                    format="%(asctime)s %(levelname)s %(name)s: %(message)s")
asyncio.run(main())
