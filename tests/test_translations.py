"""Translation, enum-state and manifest consistency checks without Home Assistant."""

from importlib import import_module
import json
from pathlib import Path
import string
import sys
from types import ModuleType
import unittest
from unittest.mock import patch

COMPONENT = Path(__file__).resolve().parents[1] / "custom_components/veolia_compteur"
TRANSLATIONS = COMPONENT / "translations"

package = ModuleType("veolia_translations_test")
package.__path__ = [str(COMPONENT)]
with patch.dict(sys.modules, {package.__name__: package}):
    finance = import_module(f"{package.__name__}.finance")


def _flatten(data: dict, prefix: str = "") -> dict[str, str]:
    flat: dict[str, str] = {}
    for key, value in data.items():
        path = f"{prefix}.{key}" if prefix else key
        if isinstance(value, dict):
            flat.update(_flatten(value, path))
        else:
            flat[path] = value
    return flat


def _placeholders(text: str) -> set[str]:
    return {name for _, name, _, _ in string.Formatter().parse(text) if name is not None}


class TranslationTests(unittest.TestCase):
    def test_strings_matches_english(self) -> None:
        strings = json.loads((COMPONENT / "strings.json").read_text(encoding="utf-8"))
        english = json.loads((TRANSLATIONS / "en.json").read_text(encoding="utf-8"))
        self.assertEqual(strings, english)

    def test_translation_parity_and_placeholders(self) -> None:
        source = _flatten(json.loads((COMPONENT / "strings.json").read_text(encoding="utf-8")))
        files = sorted(TRANSLATIONS.glob("*.json"))
        self.assertTrue(files)
        for path in files:
            with self.subTest(language=path.stem):
                translated = _flatten(json.loads(path.read_text(encoding="utf-8")))
                self.assertEqual(sorted(translated), sorted(source))
                for key, expected in source.items():
                    self.assertTrue(str(translated[key]).strip(), key)
                    self.assertEqual(_placeholders(translated[key]), _placeholders(expected), key)

    def test_every_form_field_is_explained(self) -> None:
        for path in sorted(TRANSLATIONS.glob("*.json")):
            data = json.loads(path.read_text(encoding="utf-8"))
            for flow in ("config", "options"):
                for step, form in data[flow]["step"].items():
                    with self.subTest(language=path.stem, flow=flow, step=step):
                        self.assertEqual(form.get("data", {}).keys(), form.get("data_description", {}).keys())

    def test_enum_states_match_finance_constants(self) -> None:
        strings = json.loads((COMPONENT / "strings.json").read_text(encoding="utf-8"))
        sensors = strings["entity"]["sensor"]
        self.assertEqual(
            sorted(sensors["price_match"]["state"]),
            sorted(finance.PRICE_MATCHES),
        )
        self.assertEqual(
            sorted(sensors["forecast_price_source"]["state"]),
            sorted(finance.FORECAST_SOURCES),
        )

    def test_manifest_required_keys(self) -> None:
        manifest = json.loads((COMPONENT / "manifest.json").read_text(encoding="utf-8"))
        for key in ("domain", "name", "version", "config_flow", "iot_class"):
            self.assertIn(key, manifest)
            self.assertTrue(manifest[key] not in (None, ""))

    def test_card_shows_the_integration_version(self) -> None:
        manifest = json.loads((COMPONENT / "manifest.json").read_text(encoding="utf-8"))
        card = (COMPONENT / "www/ha-veolia-compteur-card.js").read_text(encoding="utf-8")
        self.assertIn(f'const VERSION = "{manifest["version"]}";', card)
