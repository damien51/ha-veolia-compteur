"""Serve the dashboard card shipped with the integration, and declare it as a dashboard resource."""

import asyncio
from pathlib import Path

from homeassistant.components.frontend import add_extra_js_url, remove_extra_js_url
from homeassistant.components.http import StaticPathConfig
from homeassistant.components.lovelace.const import LOVELACE_DATA, MODE_STORAGE
from homeassistant.core import HomeAssistant
from homeassistant.helpers import issue_registry as ir
from homeassistant.loader import async_get_integration
from homeassistant.util.hass_dict import HassKey

from .const import DOMAIN

FILENAME = "ha-veolia-compteur-card.js"
CARD_URL = f"/{DOMAIN}/{FILENAME}"
SEPARATE_CARD_ISSUE = "separate_card"
# Two meters set up at the same time must not add the resource twice.
LOCK: HassKey[asyncio.Lock] = HassKey(f"{DOMAIN}_card")


async def async_serve_card(hass: HomeAssistant) -> None:
    """Publish the file. A path can only be registered once per start of Home Assistant."""
    hass.data[LOCK] = asyncio.Lock()
    path = Path(__file__).parent / "www" / FILENAME
    await hass.http.async_register_static_paths([StaticPathConfig(CARD_URL, str(path), True)])


def _is_ours(url: str) -> bool:
    return url.partition("?")[0] == CARD_URL


async def async_add_card(hass: HomeAssistant) -> None:
    """Load the card in every dashboard. The version in the address renews the browsers' cache."""
    integration = await async_get_integration(hass, DOMAIN)
    url = f"{CARD_URL}?v={integration.version}"
    lovelace = hass.data.get(LOVELACE_DATA)
    if lovelace is None:
        return
    async with hass.data.setdefault(LOCK, asyncio.Lock()):
        await lovelace.resources.async_get_info()  # Reads the saved resources if nobody has yet.
        items = list(lovelace.resources.async_items())
        ours = next((item for item in items if _is_ours(item["url"])), None)
        if lovelace.resource_mode != MODE_STORAGE:
            # Resources declared in YAML are read-only.
            if ours is None and "frontend" in hass.config.components:
                add_extra_js_url(hass, url)
        elif ours is None:
            await lovelace.resources.async_create_item({"res_type": "module", "url": url})
        elif ours["url"] != url:
            await lovelace.resources.async_update_item(ours["id"], {"url": url})

    # The card used to be installed separately. The browser keeps whichever copy loads first,
    # so an old one can hide this one. Its resource belongs to the user: ask, do not delete.
    if any(FILENAME in item["url"] and not _is_ours(item["url"]) for item in items):
        ir.async_create_issue(
            hass, DOMAIN, SEPARATE_CARD_ISSUE,
            is_fixable=False,
            severity=ir.IssueSeverity.WARNING,
            translation_key=SEPARATE_CARD_ISSUE,
            learn_more_url="https://github.com/damien51/ha-veolia-compteur/blob/main/docs/carte.md#ancienne-carte",
        )
    else:
        ir.async_delete_issue(hass, DOMAIN, SEPARATE_CARD_ISSUE)


async def async_remove_card(hass: HomeAssistant) -> None:
    """Take the resource back with the last meter."""
    ir.async_delete_issue(hass, DOMAIN, SEPARATE_CARD_ISSUE)
    lovelace = hass.data.get(LOVELACE_DATA)
    if lovelace is None:
        return
    async with hass.data.setdefault(LOCK, asyncio.Lock()):
        if lovelace.resource_mode != MODE_STORAGE:
            if "frontend" in hass.config.components:
                integration = await async_get_integration(hass, DOMAIN)
                remove_extra_js_url(hass, f"{CARD_URL}?v={integration.version}")
            return
        await lovelace.resources.async_get_info()
        for item in list(lovelace.resources.async_items()):
            if _is_ours(item["url"]):
                await lovelace.resources.async_delete_item(item["id"])
