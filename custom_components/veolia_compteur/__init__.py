"""Read-only Veolia water meter integration."""

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv

from .const import CONF_FINANCES, DOMAIN
from .coordinator import VeoliaCoordinator, snapshot_store

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)
PLATFORMS = (Platform.SENSOR, Platform.BINARY_SENSOR, Platform.BUTTON)
type VeoliaEntry = ConfigEntry[VeoliaCoordinator]


async def async_migrate_entry(hass: HomeAssistant, entry: VeoliaEntry) -> bool:
    """Only 1.7.1 stored readings one day early. Wait for a successful fetch."""
    if entry.version > 3:
        return False
    if entry.version < 3:
        data = dict(entry.data)
        if entry.version == 2:
            data["restore_reading_dates"] = True
        hass.config_entries.async_update_entry(entry, version=3, data=data)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: VeoliaEntry) -> None:
    """Fetch the first readings before exposing sensors."""
    coordinator = VeoliaCoordinator(hass, entry)
    if await coordinator.async_restore():
        # Show the last readings even if Veolia is down or asks to sign in again.
        # The coordinator then handles retries and reauthentication as after any sync.
        await coordinator.async_refresh()
    else:
        await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    entry.async_on_unload(entry.add_update_listener(_async_options_updated))
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)


async def _async_options_updated(hass: HomeAssistant, entry: VeoliaEntry) -> None:
    """Apply local options immediately; reschedule only when the interval changes."""
    coordinator = entry.runtime_data
    if coordinator.finances_enabled != (entry.options.get(CONF_FINANCES) is True):
        # Add/remove the financial platforms' entities only for this meter.
        await hass.config_entries.async_reload(entry.entry_id)
        return
    coordinator.invalidate_calculations()
    coordinator.reschedule()
    if coordinator.manual_rates_changed():
        await coordinator.async_update_costs(coordinator.data.contract_start, rewrite=True)


async def async_unload_entry(hass: HomeAssistant, entry: VeoliaEntry) -> None:
    """Detach the sensors and their polling listeners."""
    await hass.config_entries.async_unload_platforms_or_raise(entry, PLATFORMS)


async def async_remove_entry(hass: HomeAssistant, entry: VeoliaEntry) -> None:
    """Delete the saved readings with the meter. Recorder keeps its own history."""
    await snapshot_store(hass, entry.entry_id).async_remove()
