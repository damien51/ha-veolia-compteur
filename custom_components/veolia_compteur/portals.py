"""Fixed Veolia portal routes and anonymous municipality search results."""

from dataclasses import dataclass
import re
from types import MappingProxyType
from unicodedata import normalize
from urllib.parse import urlsplit

from .const import DEFAULT_PORTAL, VEOLIA_URL


@dataclass(frozen=True, slots=True)
class Portal:
    """Public web app ID and fixed backend. Never accept a URL from a form."""

    name: str
    client_id: str
    backend: str = VEOLIA_URL
    prefix: str = ""

    def unique_id(self, subscription: str) -> str:
        """Shared contracts keep their historical ID; PMM has its own numbering."""
        return self.prefix + subscription

    def subscription(self, unique_id: str | None) -> str:
        """Only send the original account identifier to Veolia."""
        if not unique_id or not unique_id.startswith(self.prefix):
            raise ValueError
        raw = unique_id.removeprefix(self.prefix)
        if not raw or "_" in raw:
            raise ValueError
        return raw


# The client IDs identify public applications, never individual accounts.
PORTALS = MappingProxyType({
    DEFAULT_PORTAL: Portal("Veolia France", "3kghade1fg54739kj8pkbova8j"),
    "atlantic-eau.monespace.eau.veolia.fr": Portal("Atlantic’Eau", "91a3v5b3pef8cjbb3s0pdrnm2"),
    "brivalsmaepob.monespace.eau.veolia.fr": Portal("BRIVAL – Ouest Briard", "4bdk3i8pq1ibpva1cahdsgbigm"),
    "c-mon-o.monespace.eau.veolia.fr": Portal("C Mon O", "6vut9c2gvaeoeaf9ac7dr0i3jn"),
    "eaudelacall.monespace.eau.veolia.fr": Portal("Calléo", "60di3vchcr6e5mk8iolbm14pn9"),
    "eaudetm.monespace.eau.veolia.fr": Portal("Eau de Toulouse Métropole", "19bjc8ldefie683n889iiubjc8"),
    "coquelicot.monespace.eau.veolia.fr": Portal("Eau du Coquelicot", "690v5rk3r5mmo4830quptunplf"),
    "eaux-de-dinan.monespace.eau.veolia.fr": Portal("Eaux de Dinan", "60ou1e3jfbtfo5a5duucf6vu64"),
    "nantes-metropole.monespace.eau.veolia.fr": Portal("Nantes Métropole", "5a4d8q7puddbgli4d2t62f5rh2"),
    "odici.monespace.eau.veolia.fr": Portal("Odici", "3nf1o8d5bdf243l71m4gb60bg0"),
    "www.ea-pm.fr": Portal(
        "Perpignan Méditerranée", "54e8dri103e65defj6p67eolli",
        backend="https://prd-ael-sirius-pmm-backend.istefr.fr", prefix="pmm_",
    ),
    "sobass.monespace.eau.veolia.fr": Portal("So’Bass", "433kr2k9n661mnvr0io3g3a3vb"),
    "valyo.monespace.eau.veolia.fr": Portal("Valyo", "r8eglfhksjhp6v1b0qehbb375"),
    "monespace85.eau.veolia.fr": Portal("Vendée Eau", "55q97ufu391iajd22q9ed5qabe"),
})


def search_term(value: str) -> str:
    """Keep postal codes as strings, including leading zeroes."""
    term = normalize("NFC", value.strip())
    if re.fullmatch(r"[0-9]{5}", term) or (
        2 <= len(term) <= 80 and any(c.isalpha() for c in term)
        and all(c.isalpha() or c in " -'’" for c in term)
    ):
        return term
    raise ValueError


def _destination(row: dict) -> str | None:
    """Read the directory as a hint only. Never follow a returned URL."""
    kind = row.get("type_commune")
    url = row.get("url_redirection")
    if kind == "NON_REDIRIGE" and not url:
        return DEFAULT_PORTAL
    if kind != "REDIRIGE" or not isinstance(url, str) or not url.isprintable():
        return None
    try:
        parts = urlsplit(url)
    except ValueError:
        return None
    host = parts.netloc.lower()
    if parts.scheme == "https" and host in PORTALS:
        return host
    return None


def commune_choices(rows: object) -> dict[str, str]:
    """Collapse duplicate neighbourhoods, retaining different portal choices."""
    if not isinstance(rows, list) or len(rows) > 2000:
        raise ValueError
    choices = {}
    for row in rows:
        if not isinstance(row, dict) or not (host := _destination(row)):
            continue
        name, code = row.get("libelle"), row.get("code_postal")
        if (not isinstance(name, str) or not name.strip() or len(name) > 120
                or not name.isprintable() or not isinstance(code, str)
                or not re.fullmatch(r"[0-9]{5}", code)):
            continue
        label = f"{name.strip()} ({code}) — {PORTALS[host].name}"
        choices[label] = host
    return dict(sorted(choices.items()))
