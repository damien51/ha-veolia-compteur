"""Manual synchronization for a Veolia subscription."""

from homeassistant.components.button import ButtonDeviceClass, ButtonEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import VeoliaEntry

PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant, entry: VeoliaEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    """Register one refresh button per subscription."""
    async_add_entities([RefreshButton(entry)])


class RefreshButton(ButtonEntity):
    """Use the same debounced refresh as automatic polling."""

    _attr_has_entity_name = True
    _attr_translation_key = "refresh"
    _attr_device_class = ButtonDeviceClass.UPDATE
    _attr_icon = "mdi:refresh"

    def __init__(self, entry: VeoliaEntry) -> None:
        self._coordinator = entry.runtime_data
        self._attr_device_info = self._coordinator.device_info
        self._attr_unique_id = f"{entry.unique_id}_refresh"

    async def async_press(self) -> None:
        """Ask Veolia for the latest available readings."""
        await self._coordinator.async_request_refresh()
