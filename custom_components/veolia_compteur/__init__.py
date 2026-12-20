"""Read-only Veolia water meter integration."""

from datetime import timedelta

from homeassistant.components.recorder import get_instance
from homeassistant.components.recorder.statistics import clear_statistics_range
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv
from homeassistant.util import dt as dt_util

from .const import DOMAIN
from .coordinator import VeoliaCoordinator
from .statistics import cost_statistic_id, statistic_id

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)
PLATFORMS = (Platform.SENSOR, Platform.BINARY_SENSOR, Platform.BUTTON)
type VeoliaEntry = ConfigEntry[VeoliaCoordinator]


async def async_migrate_entry(hass: HomeAssistant, entry: VeoliaEntry) -> bool:
    """Drop statistics imported before volumes used the consumption day."""
    if entry.version == 1:
        recorder = get_instance(hass)
        sources = [
            statistic_id(str(entry.unique_id)),
            cost_statistic_id(str(entry.unique_id)),
        ]
        await recorder.async_add_executor_job(
            clear_statistics_range,
            recorder,
            sources,
            dt_util.utc_from_timestamp(0),
            dt_util.utcnow() + timedelta(days=2),
        )
        hass.config_entries.async_update_entry(entry, version=2)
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
    interval = coordinator.configured_interval(entry)
    if coordinator.update_interval != interval:
        coordinator.update_interval = interval
        await coordinator.async_request_refresh()
    else:
        coordinator.async_update_listeners()
        await coordinator.async_update_costs(coordinator.data.contract_start)


async def async_unload_entry(hass: HomeAssistant, entry: VeoliaEntry) -> None:
    """Detach the sensors and their polling listeners."""
    await hass.config_entries.async_unload_platforms_or_raise(entry, PLATFORMS)
