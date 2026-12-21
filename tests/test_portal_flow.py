"""Exercise portal selection with stand-ins for the HA forms, not a running Core."""

from importlib import import_module
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace
import unittest
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4


class FlowHost:
    """Capture step results and unique IDs without loading Home Assistant."""

    def __init_subclass__(cls, domain):
        pass

    hass = object()
    source = "user"
    async_show_form = async_show_menu = async_create_entry = async_abort = staticmethod(dict)

    async def async_set_unique_id(self, value):
        self.unique_id = value

    def _abort_if_unique_id_configured(self):
        pass

    def _abort_if_unique_id_mismatch(self):
        assert self.unique_id == self.entry.unique_id

    def async_update_reload_and_abort(self, entry, **kwargs):
        return kwargs


package = ModuleType("veolia_flow_test")
package.__path__ = [str(Path(__file__).resolve().parents[1] / "custom_components/veolia_compteur")]
selectors = MagicMock()
selectors.SelectSelectorConfig = dict
selectors.SelectSelector = lambda config: config
schemas = SimpleNamespace(Schema=dict, Secret=str, Optional=str,
                          Required=lambda key, default=None: (key, default))
with patch.dict(sys.modules, {
    package.__name__: package,
    "probatio": schemas,
    "homeassistant.config_entries": SimpleNamespace(
        SOURCE_REAUTH="reauth", SOURCE_RECONFIGURE="reconfigure", ConfigEntry=object,
        ConfigFlow=FlowHost, ConfigFlowResult=dict, OptionsFlow=object,
    ),
    "homeassistant.const": SimpleNamespace(CONF_EMAIL="email", CONF_PASSWORD="password"),
    "homeassistant.core": SimpleNamespace(callback=lambda func: func),
    "homeassistant.exceptions": SimpleNamespace(ConfigEntryAuthFailed=PermissionError),
    "homeassistant.helpers.selector": selectors,
    "homeassistant.helpers.update_coordinator": SimpleNamespace(UpdateFailed=ConnectionError),
}):
    api = import_module(f"{package.__name__}.api")
    sys.modules[f"{package.__name__}.coordinator"] = SimpleNamespace(
        ChooseSubscription=api.ChooseSubscription, async_login=None, async_lookup_communes=None,
    )
    flow = import_module(f"{package.__name__}.config_flow")


class PortalFlowTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.flow = flow.VeoliaConfigFlow()
        self.credentials = {"email": "user@example.invalid", "password": uuid4().hex}
        self.account = SimpleNamespace(account_data=SimpleNamespace(id_abonnement="123"))
        self.login = AsyncMock(return_value=self.account)
        self.lookup = AsyncMock()
        self.enterContext(patch.object(flow, "async_login", self.login))
        self.enterContext(patch.object(flow, "async_lookup_communes", self.lookup))

    async def test_manual_default_and_unknown_portal(self):
        form = await self.flow.async_step_portal()
        options = form["data_schema"]["portal", "eau.veolia.fr"]["options"]
        self.assertEqual(len(options), 14)
        result = await self.flow.async_step_portal(dict(self.credentials, portal="unknown.invalid"))
        self.assertEqual(result["reason"], "invalid_portal")
        self.login.assert_not_awaited()
        self.lookup.assert_not_awaited()

    async def test_lookup_then_multiple_subscriptions(self):
        host = "www.ea-pm.fr"
        self.lookup.return_value = {"Town A": flow.DEFAULT_PORTAL, "Town B": host}
        form = await self.flow.async_step_lookup({"query": "01234"})
        self.assertEqual(form["step_id"], "commune")
        form = await self.flow.async_step_commune({"commune": "Town B"})
        self.assertIn(("portal", host), form["data_schema"])
        self.login.assert_not_awaited()
        self.login.side_effect = [api.ChooseSubscription(["123", "456"]), self.account]
        data = dict(self.credentials, portal=host)
        form = await self.flow.async_step_portal(data)
        self.assertEqual(form["step_id"], "subscription")
        result = await self.flow.async_step_subscription({"subscription": "123"})
        self.login.assert_awaited_with(self.flow.hass, data, "123")
        self.assertEqual(result["data"], data)
        self.assertEqual(self.flow.unique_id, "pmm_123")
        self.assertIsNone(self.flow._credentials)

    async def test_lookup_failure_never_starts_login(self):
        self.lookup.side_effect = [ValueError(), ConnectionError(), {}]
        for error in ("invalid_query", "lookup_failed", "no_commune"):
            result = await self.flow.async_step_lookup({"query": "Example"})
            self.assertIn(error, result["errors"].values())
        manual = await self.flow.async_step_lookup({})
        self.assertEqual(manual["step_id"], "portal")
        self.login.assert_not_awaited()

    async def test_legacy_reauth_and_regional_reconfiguration_cannot_switch_portals(self):
        for source, stored, uid in [
            ("reauth", {}, "123"),
            ("reconfigure", {"portal": "www.ea-pm.fr"}, "pmm_123"),
        ]:
            with self.subTest(source=source):
                self.flow.source = source
                self.flow.entry = SimpleNamespace(data=stored, unique_id=uid)
                self.flow._get_reauth_entry = self.flow._get_reconfigure_entry = lambda: self.flow.entry
                step = (self.flow.async_step_reauth_confirm if source == "reauth"
                        else self.flow.async_step_reconfigure)
                result = await step(dict(self.credentials, portal="unknown.invalid"))
                expected = dict(self.credentials, portal=stored.get("portal", "eau.veolia.fr"))
                self.login.assert_awaited_with(self.flow.hass, expected, "123")
                self.assertEqual(result["data_updates"], expected)
                self.assertEqual(self.flow.unique_id, uid)
