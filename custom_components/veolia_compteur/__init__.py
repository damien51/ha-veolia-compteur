"""Read-only Veolia water meter integration."""

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.typing import ConfigType

from .card import async_add_card, async_remove_card, async_serve_card
from .const import CONF_FINANCES, DOMAIN
from .coordinator import VeoliaCoordinator, snapshot_store

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)
PLATFORMS = (Platform.SENSOR, Platform.BINARY_SENSOR, Platform.BUTTON)
type VeoliaEntry = ConfigEntry[VeoliaCoordinator]


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Serve the dashboard card once, whatever the number of meters."""
    await async_serve_card(hass)
    return True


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
    """Expose the saved readings at once. Only a meter without any waits for Veolia."""
    await async_add_card(hass)
    coordinator = VeoliaCoordinator(hass, entry)
    restored = await coordinator.async_restore()
    if not restored:
        await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    entry.async_on_unload(entry.add_update_listener(_async_options_updated))
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    if restored:
        # Home Assistant does not wait for a background task to finish starting, and cancels
        # it on unload. The coordinator handles retries and reauthentication as after any sync.
        entry.async_create_background_task(hass, coordinator.async_refresh(), f"{DOMAIN} first sync")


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
    """Delete the saved readings with the meter, and the card with the last one. Recorder keeps its own history."""
    await snapshot_store(hass, entry.entry_id).async_remove()
    if not hass.config_entries.async_entries(DOMAIN):
        await async_remove_card(hass)
