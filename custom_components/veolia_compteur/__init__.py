"""Read-only Veolia water meter integration."""

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv

from .const import CONF_FINANCES, DOMAIN
from .coordinator import VeoliaCoordinator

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
    interval = coordinator.configured_interval(entry)
    if coordinator.update_interval != interval:
        coordinator.update_interval = interval
        await coordinator.async_request_refresh()
    else:
        coordinator.invalidate_finance_summary()
        coordinator.async_update_listeners()
        await coordinator.async_update_costs(coordinator.data.contract_start)


async def async_unload_entry(hass: HomeAssistant, entry: VeoliaEntry) -> None:
    """Detach the sensors and their polling listeners."""
    await hass.config_entries.async_unload_platforms_or_raise(entry, PLATFORMS)
