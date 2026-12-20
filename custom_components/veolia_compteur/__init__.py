"""Read-only Veolia water meter integration."""

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv

from .const import DOMAIN
from .coordinator import VeoliaCoordinator

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)
PLATFORMS = (Platform.SENSOR,)
type VeoliaEntry = ConfigEntry[VeoliaCoordinator]


async def async_setup_entry(hass: HomeAssistant, entry: VeoliaEntry) -> None:
    """Fetch the first readings before exposing sensors."""
    coordinator = VeoliaCoordinator(hass, entry)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)


async def async_unload_entry(hass: HomeAssistant, entry: VeoliaEntry) -> None:
    """Detach the sensors and their polling listeners."""
    await hass.config_entries.async_unload_platforms_or_raise(entry, PLATFORMS)
