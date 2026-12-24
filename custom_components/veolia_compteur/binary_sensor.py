"""Reading age alert using local calendar days."""

from datetime import datetime

from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.event import async_track_time_change
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import dt as dt_util

from . import VeoliaEntry
from .const import CONF_DELAY_LIMIT, DEFAULT_DELAY_LIMIT
from .coordinator import VeoliaCoordinator

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant, entry: VeoliaEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    """Add the delay alert for this meter."""
    async_add_entities([
        ReadingOverdue(entry), ConsistencyProblem(entry),
        *(UsageAlert(entry, key) for key in ("high_usage", "suspected_leak", "away_usage")),
    ])
    if entry.runtime_data.finances_enabled:
        async_add_entities([PlanActive(entry)])


class PlanActive(CoordinatorEntity[VeoliaCoordinator], BinarySensorEntity):
    """Whether the current schedule has an upcoming instalment."""

    _attr_has_entity_name = True
    _attr_translation_key = "plan_active"
    _attr_icon = "mdi:calendar-month"

    def __init__(self, entry: VeoliaEntry) -> None:
        super().__init__(entry.runtime_data)
        self._attr_unique_id = f"{entry.unique_id}_plan_active"
        self._attr_device_info = self.coordinator.device_info

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self.async_on_remove(
            async_track_time_change(self.hass, self._midnight, hour=0, minute=0, second=0)
        )

    @callback
    def _midnight(self, now: datetime) -> None:
        self.async_write_ha_state()

    @property
    def available(self) -> bool:
        """Unlike readings, the schedule is not saved: wait for the first sync."""
        return super().available and not self.coordinator.first_sync_pending

    @property
    def is_on(self) -> bool | None:
        return self.coordinator.finance_summary.get("plan_active")


class UsageAlert(CoordinatorEntity[VeoliaCoordinator], BinarySensorEntity):
    """Delayed daily consumption warnings, not live leak detectors."""

    _attr_has_entity_name = True
    _attr_device_class = BinarySensorDeviceClass.PROBLEM

    def __init__(self, entry, key):
        super().__init__(entry.runtime_data)
        self._attr_translation_key = key
        self._attr_unique_id = f"{entry.unique_id}_{key}"
        self._attr_device_info = self.coordinator.device_info

    @property
    def available(self) -> bool:
        """The last known readings still apply during a connection failure."""
        return self.coordinator.data is not None

    def _result(self):
        return self.coordinator.alerts[self._attr_translation_key]

    @property
    def is_on(self):
        return self._result()[0]

    @property
    def extra_state_attributes(self):
        return self._result()[1]


class ConsistencyProblem(CoordinatorEntity[VeoliaCoordinator], BinarySensorEntity):
    """Signal unresolved gaps or mismatches with Veolia."""

    _attr_has_entity_name = True
    _attr_translation_key = "consistency_problem"
    _attr_device_class = BinarySensorDeviceClass.PROBLEM

    def __init__(self, entry: VeoliaEntry) -> None:
        super().__init__(entry.runtime_data)
        self._attr_unique_id = f"{entry.unique_id}_consistency_problem"
        self._attr_device_info = self.coordinator.device_info

    @property
    def available(self) -> bool:
        """The last known readings still apply during a connection failure."""
        return self.coordinator.data is not None

    @property
    def is_on(self) -> bool | None:
        return self.coordinator.data.audit["consistency_problem"]


class ReadingOverdue(CoordinatorEntity[VeoliaCoordinator], BinarySensorEntity):
    """Flag a delay strictly greater than the configured number of days."""

    _attr_has_entity_name = True
    _attr_translation_key = "reading_overdue"
    _attr_device_class = BinarySensorDeviceClass.PROBLEM

    def __init__(self, entry: VeoliaEntry) -> None:
        super().__init__(entry.runtime_data)
        self._attr_unique_id = f"{entry.unique_id}_reading_overdue"
        self._attr_device_info = self.coordinator.device_info

    async def async_added_to_hass(self) -> None:
        """Age the last reading even when no new reading arrives."""
        await super().async_added_to_hass()
        self.async_on_remove(
            async_track_time_change(self.hass, self._midnight, hour=0, minute=0, second=0)
        )

    @callback
    def _midnight(self, now: datetime) -> None:
        self.async_write_ha_state()

    @property
    def available(self) -> bool:
        """Keep evaluating the last known reading during a connection failure."""
        return self.coordinator.data is not None

    @property
    def is_on(self) -> bool | None:
        """A missing date is unknown, not a healthy reading."""
        day = self.coordinator.data.reading_date
        if day is None:
            return None
        limit = self.coordinator.entry.options.get(CONF_DELAY_LIMIT, DEFAULT_DELAY_LIMIT)
        return (dt_util.now().date() - day).days > limit
