"""Run the published blueprints in a real Home Assistant, on simulated Veolia readings.

Run separately, with Home Assistant installed, like core_history.py. The daily check is
started like its timer would, with its conditions, instead of waiting for the hour.
"""

from datetime import UTC, date, timedelta
from pathlib import Path
from shutil import copytree
from unittest import main
from unittest.mock import patch

from homeassistant.components import persistent_notification
from homeassistant.components.automation import DATA_COMPONENT
from homeassistant.helpers import entity_registry as er

from core_history import DOMAIN, RealHome, days

BLUEPRINTS = Path(__file__).resolve().parents[1] / "blueprints/automation/veolia_compteur"
PHONE = "notify.telephone"


def automation(name, **inputs):
    return {
        "id": name, "alias": name,
        "use_blueprint": {"path": f"damien51/{name}.yaml", "input": {"notifications": [PHONE], **inputs}},
    }


class CoreBlueprints(RealHome):
    alerts = [f"binary_sensor.veolia_compteur_90001_{key}" for key in (
        "suspected_leak", "high_consumption", "high_consumption_during_vacation",
    )]
    extra_config = {"automation": [
        automation("fuite", capteurs=alerts),
        automation("releve_en_retard", capteur="binary_sensor.veolia_compteur_90001_reading_overdue"),
        automation("prelevement", date_prelevement="sensor.echeance", montant="sensor.montant"),
    ]}

    async def asyncSetUp(self):
        patcher = patch("homeassistant.helpers.script.utcnow", lambda: self._now(UTC))
        patcher.start()
        self.addCleanup(patcher.stop)
        self.sent = []
        await super().asyncSetUp()
        self.veolia.contract_start = date(2026, 1, 1)

    async def _start(self):
        folder = copytree(
            BLUEPRINTS, Path(self.config_dir) / "blueprints/automation/damien51", dirs_exist_ok=True
        )
        leak = folder / "fuite.yaml"
        text = leak.read_text(encoding="utf-8")
        assert "seconds: 5" in text
        leak.write_text(text.replace("seconds: 5", "milliseconds: 200"), encoding="utf-8")
        await super()._start()
        self.hass.services.async_register("notify", "send_message", lambda call: self.sent.append(call.data))

    def _steady(self, end):
        for day in days(self.veolia.contract_start, end):
            self.veolia.litres[day] = 100

    async def _check(self, name, today=None):
        """What the daily time trigger does, and how many messages it sent."""
        if today is not None:
            self.today = today
        before = len(self.sent)
        entity = self.hass.data[DATA_COMPONENT].get_entity(f"automation.{name}")
        await entity.async_trigger({"trigger": {"id": "rappel", "platform": "time"}})
        await self._settle()
        return len(self.sent) - before

    async def test_blueprints_load_with_their_defaults(self):
        self.assertEqual({p.stem for p in BLUEPRINTS.glob("*.yaml")},
                         {item["id"] for item in self.extra_config["automation"]})
        entities = list(self.hass.data[DATA_COMPONENT].entities)
        self.assertEqual(len(entities), 3)
        for entity in entities:
            self.assertEqual(self.hass.states.get(entity.entity_id).state, "on", entity.entity_id)

    async def test_leak_is_announced_once_then_repeated(self):
        self._steady(date(2026, 3, 18))
        await self._add_meter()
        registry = er.async_get(self.hass)
        for entity_id in self.alerts:
            self.assertEqual(registry.async_get(entity_id).platform, DOMAIN)
        self.assertEqual(await self._check("fuite"), 0)

        for day in days(date(2026, 3, 19), date(2026, 3, 21)):
            self.veolia.litres[day] = 400
        await self._sync(date(2026, 3, 22))
        self.assertEqual(len(self.sent), 1)  # One message for both alerts.
        message = self.sent[-1]["message"]
        self.assertEqual(message.splitlines(), [
            "Surconsommation : plus de 180 L le 21/03/2026.",
            "Suspicion de fuite : plus de 130 L par jour pendant 3 jours, jusqu’au 21/03/2026.",
            "Vérifiez vos robinets, vos toilettes et votre compteur.",
        ])
        self.assertNotIn("90001", str(self.sent))
        self.assertEqual(self.sent[-1]["entity_id"], [PHONE])
        shown = persistent_notification._async_get_or_create_notifications(self.hass)["automation.fuite"]
        self.assertEqual(shown["message"], message)

        # The same alert stays quiet until the reminder is due, even after a reload.
        count = len(self.sent)
        await self.hass.config_entries.async_reload(self.entry.entry_id)
        await self._settle()
        self.assertEqual(len(self.sent), count)
        self.assertEqual(await self._check("fuite", date(2026, 3, 24)), 0)
        self.assertEqual(await self._check("fuite", date(2026, 3, 25)), 1)
        self.assertEqual(await self._check("fuite"), 0)

    async def _leak_during_downtime(self):
        self._steady(date(2026, 3, 18))
        await self._add_meter()
        for day in days(date(2026, 3, 19), date(2026, 3, 21)):
            self.veolia.litres[day] = 400
        self.today = date(2026, 3, 22)

    async def test_leak_found_before_automations_start_is_caught_the_same_day(self):
        await self._leak_during_downtime()

        async def first_sync():
            await self.hass.async_block_till_done(wait_background_tasks=True)

        with patch.object(self, "_before_started", first_sync):
            await self._restart()
        self.assertEqual(self.hass.states.get(self.alerts[0]).state, "on")
        self.assertEqual(self.sent, [])
        self.assertEqual(await self._check("fuite"), 1)

    async def test_leak_found_by_the_first_sync_after_startup_is_announced_at_once(self):
        await self._leak_during_downtime()
        await self._restart_while_veolia_is_slow()
        self.assertEqual(self.hass.states.get(self.alerts[0]).state, "off")
        self.veolia.hold.set()
        self.veolia.hold = None
        await self._settle()
        self.assertEqual(self.hass.states.get(self.alerts[0]).state, "on")
        self.assertEqual(len(self.sent), 1)
        self.assertEqual(await self._check("fuite"), 0)

    async def test_vacation_message(self):
        self._steady(date(2026, 3, 18))
        await self._add_meter()
        self.hass.config_entries.async_update_entry(self.entry, options={
            **self.entry.options, "away_start": "2026-03-17", "away_end": "2026-03-30",
        })
        await self._settle()
        self.assertEqual(len(self.sent), 1)
        self.assertIn("Vacances : plus de 20 L par jour, sur 2 jours d’absence.", self.sent[-1]["message"])

    async def test_late_reading(self):
        self._steady(date(2026, 3, 18))
        await self._add_meter()
        self.assertEqual(await self._check("releve_en_retard"), 0)
        await self._sync(date(2026, 3, 23))
        self.assertEqual(self.sent, [])  # Not at midnight: only at the chosen time.
        self.assertEqual(await self._check("releve_en_retard"), 1)
        self.assertEqual(await self._check("releve_en_retard", date(2026, 3, 29)), 0)
        self.assertEqual(await self._check("releve_en_retard", date(2026, 3, 30)), 1)

    async def test_payment(self):
        due = date(2026, 4, 10)
        for state in ("unknown", "unavailable"):
            self.hass.states.async_set("sensor.echeance", state)
            self.assertEqual(await self._check("prelevement", due), 0)
        self.hass.states.async_set("sensor.echeance", due.isoformat())
        self.hass.states.async_set("sensor.montant", "42.5")
        self.assertEqual(await self._check("prelevement", due - timedelta(days=3)), 0)
        # The day it was due to run was missed: the next one catches up, only once.
        self.assertEqual(await self._check("prelevement", due - timedelta(days=1)), 1)
        self.assertEqual(self.sent[-1]["message"], "Veolia prévoit un prélèvement de 42,50 € le 10/04/2026.")
        self.assertEqual(await self._check("prelevement", due), 0)

        self.hass.states.async_set("sensor.echeance", "2026-05-10")
        self.hass.states.async_set("sensor.montant", "unknown")
        self.assertEqual(await self._check("prelevement", date(2026, 5, 8)), 1)
        self.assertEqual(self.sent[-1]["message"], "Veolia prévoit un prélèvement le 10/05/2026.")


if __name__ == "__main__":
    main()
