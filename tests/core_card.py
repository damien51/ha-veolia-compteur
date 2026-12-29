"""Check, in a real Home Assistant, that the shipped card is served and declared once.

Run separately, with Home Assistant installed, like core_history.py.
"""

from datetime import date
from pathlib import Path
from types import SimpleNamespace
from unittest import main
from unittest.mock import patch

from homeassistant.components.lovelace.const import LOVELACE_DATA
from homeassistant.helpers import issue_registry as ir

from core_history import DOMAIN, RealHome
from custom_components.veolia_compteur import card

SEPARATE = "/hacsfiles/ha-veolia-compteur-card/ha-veolia-compteur-card.js?hacstag=1"
OTHER = "/local/other-card.js"


class CoreCard(RealHome):
    async def asyncSetUp(self):
        await super().asyncSetUp()
        self._publish(date(2026, 3, 1), date(2026, 3, 18))

    @property
    def resources(self):
        return self.hass.data[LOVELACE_DATA].resources

    async def _urls(self):
        await self.resources.async_get_info()
        return sorted(item["url"] for item in self.resources.async_items())

    @property
    def issue(self):
        return ir.async_get(self.hass).async_get_issue(DOMAIN, card.SEPARATE_CARD_ISSUE)

    async def test_served_and_declared_once_then_removed_with_the_meter(self):
        await self.resources.async_create_item({"res_type": "module", "url": OTHER})
        await self._add_meter()
        ours, = set(await self._urls()) - {OTHER}
        self.assertRegex(ours, rf"^/{DOMAIN}/ha-veolia-compteur-card\.js\?v=\d+\.\d+\.\d+$")
        self.assertIsNone(self.issue)

        routes = {r.canonical: r for r in self.hass.http.app.router.resources()}
        self.assertIn(ours.partition("?")[0], routes)
        self.assertTrue((Path(card.__file__).parent / "www" / card.FILENAME).is_file())

        await self._restart()
        await self.hass.config_entries.async_reload(self.entry.entry_id)
        await self._settle()
        self.assertEqual(await self._urls(), sorted([OTHER, ours]))

        await self.hass.config_entries.async_remove(self.entry.entry_id)
        self.assertEqual(await self._urls(), [OTHER])
        # Adding a meter again without a restart brings the card back.
        await self._add_meter()
        self.assertEqual(await self._urls(), sorted([OTHER, ours]))

    async def test_update_renews_the_address(self):
        await self._add_meter()
        with patch.object(card, "async_get_integration", return_value=SimpleNamespace(version="99.0.0")):
            await card.async_add_card(self.hass)
        self.assertEqual(await self._urls(), [f"{card.CARD_URL}?v=99.0.0"])

    async def test_separate_card_is_reported_and_left_in_place(self):
        separate = await self.resources.async_create_item({"res_type": "module", "url": SEPARATE})
        await self._add_meter()
        self.assertEqual(len(await self._urls()), 2)
        self.assertIsNotNone(self.issue)
        await self.resources.async_delete_item(separate["id"])
        await self._restart()
        self.assertIsNone(self.issue)
        self.assertEqual(len(await self._urls()), 1)


class CoreCardYaml(RealHome):
    extra_config = {"lovelace": {"resource_mode": "yaml", "resources": [{"url": OTHER, "type": "module"}]}}

    async def test_yaml_resources_are_not_modified(self):
        self._publish(date(2026, 3, 1), date(2026, 3, 18))
        self.hass.config.components.add("frontend")  # Its files are not installed everywhere tests run.
        with (
            patch.object(card, "add_extra_js_url") as add,
            patch.object(card, "remove_extra_js_url") as remove,
        ):
            await self._add_meter()
            add.assert_called_once()
            self.assertIn(card.CARD_URL, add.call_args.args[1])
            self.assertEqual([r["url"] for r in self.hass.data[LOVELACE_DATA].resources.async_items()], [OTHER])
            await self.hass.config_entries.async_remove(self.entry.entry_id)
            remove.assert_called_once_with(self.hass, add.call_args.args[1])
        self.assertEqual(self.hass.config_entries.async_entries(DOMAIN), [])


if __name__ == "__main__":
    main()
