"""Run separately from the stubbed unit tests with Home Assistant installed."""

from types import SimpleNamespace
from unittest import IsolatedAsyncioTestCase, main
from unittest.mock import AsyncMock

from homeassistant.const import Platform

from custom_components.veolia_compteur import PLATFORMS, binary_sensor, button, config_flow, diagnostics, sensor
from custom_components.veolia_compteur.statistics import _cost_metadata, _volume_metadata


class CoreSmoke(IsolatedAsyncioTestCase):
    def setUp(self):
        self.coordinator = SimpleNamespace(
            device_info={"identifiers": {("veolia_compteur", "90001")}},
            finances_enabled=False,
            async_request_refresh=AsyncMock(),
        )
        self.entry = SimpleNamespace(unique_id="90001", runtime_data=self.coordinator)

    async def test_platforms_and_opt_in(self):
        self.assertEqual(set(PLATFORMS), {Platform.SENSOR, Platform.BINARY_SENSOR, Platform.BUTTON})
        self.assertTrue(callable(config_flow.VeoliaConfigFlow.async_step_user))
        self.assertTrue(callable(diagnostics.async_get_config_entry_diagnostics))
        for enabled in (False, True):
            self.coordinator.finances_enabled = enabled
            entities = []
            for platform in (sensor, binary_sensor, button):
                await platform.async_setup_entry(None, self.entry, entities.extend)
            ids = {entity.unique_id for entity in entities}
            self.assertEqual(len(ids), len(entities))
            self.assertIn("90001_daily", ids)
            self.assertIn("90001_refresh", ids)
            self.assertEqual("90001_invoice_amount" in ids, enabled)
            self.assertEqual("90001_plan_total" in ids, enabled)
            if enabled:
                plan = next(e for e in entities if e.unique_id == "90001_plan_total")
                self.assertIn("schedule", plan._unrecorded_attributes)

    async def test_refresh(self):
        await button.RefreshButton(self.entry).async_press()
        self.coordinator.async_request_refresh.assert_awaited_once_with()

    def test_recorder_contract(self):
        for factory, key, unit in ((_volume_metadata, "eau", "L"), (_cost_metadata, "cout", "EUR")):
            metadata = factory("90001")
            self.assertEqual(metadata["statistic_id"], f"veolia_compteur:{key}_90001")
            self.assertEqual(metadata["unit_of_measurement"], unit)
            self.assertTrue(metadata["has_sum"])


if __name__ == "__main__":
    main()
