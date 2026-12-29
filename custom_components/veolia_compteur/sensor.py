"""Display the last published water readings and current calendar totals."""

from datetime import date, datetime
from decimal import Decimal

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import PERCENTAGE, EntityCategory, UnitOfTime, UnitOfVolume
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.event import async_track_time_change
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import dt as dt_util

from . import VeoliaEntry
from .const import CONF_ANNUAL_FEE, CONF_AUTO_PRICE, CONF_PRICE_PER_M3, CONF_TARIFFS
from .coordinator import VeoliaCoordinator
from .finance import FORECAST_SOURCES, PRICE_MATCHES
from .models import DailyAverage, PeriodChange, WeekSummary, tariff_on

PARALLEL_UPDATES = 0

# "daily" and "weekly" are tied to the last reading, not the current month.
YEAR_KEYS = frozenset({"previous_year", "min_day", "max_day", "average_year"})
CALENDAR_KEYS = YEAR_KEYS | {
    "monthly", "yearly", "monthly_change", "year_change", "previous_month",
    "month_delta", "year_delta", "year_percent", "average_month", "min_month", "max_month",
}

FORECAST_COSTS = frozenset({"forecast_month_cost", "forecast_year_cost", "forecast_average_cost"})

# Redundant or specialised, and not shown by the companion card. Home Assistant only
# reads this default when it first registers an entity: existing meters keep theirs.
OPTIONAL_KEYS = frozenset({
    "previous_day", "previous_month", "previous_week_cost", "previous_month_cost",
    "average_year", "average_month", "forecast_daily_average", "forecast_average_cost",
    "forecast_month_remaining", "forecast_year_remaining", "year_percent", "api_gaps", "index_quality",
})

ADVANCED_UNITS = {
    "previous_day": "L",
    "previous_month": "m³",
    "previous_year": "m³",
    "day_change": PERCENTAGE,
    "year_change": PERCENTAGE,
    "max_day": "L",
    "min_day": "L",
    "max_month": "m³",
    "min_month": "m³",
    "average_90d": "L/j",
    "average_year": "L/j",
    "average_weekday": "L/j",
    "average_weekend": "L/j",
    "average_month": "m³",
}

FINANCE_UNITS = {
    **dict.fromkeys((
        "invoice_amount", "invoiced_year", "invoiced_previous_year", "invoice_delta",
        "usual_payment", "next_payment", "last_payment", "plan_total", "plan_paid", "plan_future",
    ), "EUR"),
    **dict.fromkeys((
        "billed_volume", "billed_index", "billed_year", "billed_previous_year", "billed_volume_delta",
    ), "m³"),
    "invoice_price": "EUR/m³",
    "estimated_invoice_price": "EUR/m³",
    "estimated_variable_price": "EUR/m³",
    "billed_price_year": "EUR/m³",
    "billed_price_previous_year": "EUR/m³",
    "billed_price_change": PERCENTAGE,
    "plan_progress": PERCENTAGE,
    "plan_count": None,
    "future_count": None,
}
FINANCE_SENSORS = (
    *(
        SensorEntityDescription(
            key=key, translation_key=key, device_class=SensorDeviceClass.ENUM,
            options=list(choices), icon="mdi:information-outline",
        )
        for key, choices in (
            ("price_match", PRICE_MATCHES), ("forecast_price_source", FORECAST_SOURCES),
        )
    ),
    *(
        SensorEntityDescription(
            key=key, translation_key=key, device_class=SensorDeviceClass.DATE,
        )
        for key in ("invoice_date", "billed_start", "billed_end", "next_payment_date",
                    "last_payment_date", "plan_end")
    ),
    *(
        SensorEntityDescription(
            key=key, translation_key=key, native_unit_of_measurement=unit,
            device_class=SensorDeviceClass.MONETARY if unit == "EUR" else None,
            suggested_display_precision={"EUR": 2, "m³": 3, "EUR/m³": 4, "%": 2}.get(unit),
            icon="mdi:receipt-text-outline" if unit == "EUR" else "mdi:calendar-check-outline",
        )
        for key, unit in FINANCE_UNITS.items()
    ),
)
FINANCE_KEYS = frozenset(description.key for description in FINANCE_SENSORS)

AUDIT_UNITS = {
    "month_delta": "L",
    "year_delta": "L",
    "year_percent": PERCENTAGE,
    "api_gaps": None,
    "history_gaps": None,
    "index_quality": None,
}

# Only the physical meter is a monotonic total. Daily volumes can go down,
# and the month/year counters reset independently of Home Assistant.
SENSORS = (
    *(
        SensorEntityDescription(
            key=key,
            translation_key=key,
            native_unit_of_measurement=unit,
            suggested_display_precision=3 if unit == "m³" else 2,
            icon="mdi:chart-bar",
        )
        for key, unit in ADVANCED_UNITS.items()
    ),
    SensorEntityDescription(
        key="forecast_daily_average",
        translation_key="forecast_daily_average",
        native_unit_of_measurement="L/j",
        suggested_display_precision=2,
        icon="mdi:water",
    ),
    *(
        SensorEntityDescription(
            key=key,
            translation_key=key,
            native_unit_of_measurement=unit,
            entity_category=EntityCategory.DIAGNOSTIC,
            icon="mdi:clipboard-check-outline",
        )
        for key, unit in AUDIT_UNITS.items()
    ),
    *(
        SensorEntityDescription(
            key=key,
            translation_key=key,
            device_class=SensorDeviceClass.TIMESTAMP,
            entity_category=EntityCategory.DIAGNOSTIC,
            icon="mdi:clock-outline",
        )
        for key in ("last_sync", "next_sync")
    ),
    SensorEntityDescription(
        key="water_price",
        translation_key="water_price",
        native_unit_of_measurement="EUR/m³",
        suggested_display_precision=4,
        icon="mdi:currency-eur",
    ),
    SensorEntityDescription(
        key="index",
        translation_key="index",
        device_class=SensorDeviceClass.WATER,
        state_class=SensorStateClass.TOTAL_INCREASING,
        native_unit_of_measurement=UnitOfVolume.CUBIC_METERS,
        suggested_display_precision=3,
        icon="mdi:counter",
    ),
    SensorEntityDescription(
        key="daily",
        translation_key="daily",
        device_class=SensorDeviceClass.WATER,
        native_unit_of_measurement=UnitOfVolume.LITERS,
        icon="mdi:water",
    ),
    SensorEntityDescription(
        key="reading_date",
        translation_key="reading_date",
        device_class=SensorDeviceClass.DATE,
    ),
    SensorEntityDescription(
        key="reading_delay",
        translation_key="reading_delay",
        device_class=SensorDeviceClass.DURATION,
        native_unit_of_measurement=UnitOfTime.DAYS,
        suggested_display_precision=0,
        icon="mdi:calendar-clock",
    ),
    *(
        SensorEntityDescription(
            key=key,
            translation_key=key,
            device_class=SensorDeviceClass.WATER,
            native_unit_of_measurement=UnitOfVolume.CUBIC_METERS,
            suggested_display_precision=3,
            icon="mdi:water",
        )
        for key in (
            "weekly", "previous_week", "monthly", "yearly",
            "forecast_month", "forecast_month_remaining",
            "forecast_year", "forecast_year_remaining",
        )
    ),
    *(
        SensorEntityDescription(
            key=f"{period}_cost",
            translation_key=f"{period}_cost",
            device_class=SensorDeviceClass.MONETARY,
            native_unit_of_measurement="EUR",
            suggested_display_precision=2,
            icon="mdi:currency-eur",
        )
        for period in (
            "daily", "weekly", "monthly", "yearly", "previous_week", "previous_month",
            "forecast_month", "forecast_year", "forecast_average",
        )
    ),
    *(
        SensorEntityDescription(
            key=key,
            translation_key=key,
            state_class=SensorStateClass.MEASUREMENT,
            native_unit_of_measurement=unit,
            suggested_display_precision=1,
            icon=icon,
        )
        for key, unit, icon in (
            ("weekly_change", PERCENTAGE, "mdi:chart-line"),
            ("monthly_change", PERCENTAGE, "mdi:chart-line"),
            ("average_7d", "L/j", "mdi:water"),
            ("average_30d", "L/j", "mdi:water"),
        )
    ),
)


async def async_setup_entry(
    hass: HomeAssistant, entry: VeoliaEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    """Group all readings under one device for this subscription."""
    async_add_entities(VeoliaSensor(entry, description) for description in SENSORS)
    if entry.runtime_data.finances_enabled:
        async_add_entities(VeoliaSensor(entry, description) for description in FINANCE_SENSORS)


class VeoliaSensor(CoordinatorEntity[VeoliaCoordinator], SensorEntity):
    """Expose one reading from the shared coordinator."""

    _attr_has_entity_name = True
    # The card reads the live schedule. Avoid archiving each copy in Recorder.
    _unrecorded_attributes = frozenset({"schedule"})

    def __init__(self, entry: VeoliaEntry, description: SensorEntityDescription) -> None:
        super().__init__(entry.runtime_data)
        self.entity_description = description
        self._source_key = description.key.removesuffix("_cost")
        self._calendar_bound = self._source_key in CALENDAR_KEYS or self._source_key.startswith("forecast_")
        self._attr_unique_id = f"{entry.unique_id}_{description.key}"
        self._attr_entity_registry_enabled_default = description.key not in OPTIONAL_KEYS
        self._attr_device_info = self.coordinator.device_info

    @property
    def available(self) -> bool:
        """Dated readings stay meaningful during an outage; payments and deadlines do not."""
        if self._source_key in ("last_sync", "water_price"):
            return True
        if self._source_key in FINANCE_KEYS or self._source_key == "next_sync":
            return super().available and not self.coordinator.first_sync_pending
        if (
            self.coordinator.first_sync_pending and self.entity_description.key in FORECAST_COSTS
            and self.coordinator.entry.options.get(CONF_AUTO_PRICE) is True
        ):
            # The automatic price needs the invoices: do not show the manual one in between.
            return False
        return self.coordinator.data is not None

    async def async_added_to_hass(self) -> None:
        """Apply local date changes even if Veolia has no new data."""
        await super().async_added_to_hass()
        if (self._source_key in ("reading_delay", "water_price") or self._source_key in FINANCE_KEYS
                or self._calendar_bound):
            self.async_on_remove(
                async_track_time_change(
                    self.hass, self._midnight, hour=0, minute=0, second=0
                )
            )

    @callback
    def _midnight(self, now: datetime) -> None:
        """Expire calendar values and update time-sensitive prices without network I/O."""
        daily_price = self._source_key.startswith("forecast_") and self.entity_description.key.endswith("_cost")
        if not self._calendar_bound or daily_price or now.day == 1:
            self.async_write_ha_state()

    def _stale_period(self) -> bool:
        if not self._calendar_bound:
            return False
        reference = self.coordinator.data.billing_month
        today = dt_util.now().date()
        if self._source_key in YEAR_KEYS:
            return reference.year != today.year
        return reference != today.replace(day=1)

    @property
    def native_value(self) -> float | Decimal | date | datetime | str | None:
        """Expose a numeric value or date, preserving unknowns."""
        if self._stale_period():
            return None
        if self._source_key in FINANCE_KEYS:
            return self.coordinator.finance_summary.get(self._source_key)
        if self.entity_description.key in ADVANCED_UNITS:
            return self.coordinator.data.advanced.get(self._source_key, (None, None))[0]
        if self._source_key.startswith("forecast_"):
            return self.coordinator.forecasts.get(self.entity_description.key)
        if self._source_key in AUDIT_UNITS:
            return self.coordinator.data.audit[self._source_key]
        if self._source_key == "water_price":
            options = self.coordinator.entry.options
            if (price := options.get(CONF_PRICE_PER_M3)) is None:
                return None
            return tariff_on(
                dt_util.now().date(), price,
                options.get(CONF_ANNUAL_FEE, 0.0), options.get(CONF_TARIFFS),
            )[0]
        if self._source_key == "last_sync":
            return self.coordinator.last_update_success_time
        if self._source_key == "next_sync":
            return self.coordinator.next_sync
        if self.entity_description.key == "reading_delay":
            day = self.coordinator.data.reading_date
            return (dt_util.now().date() - day).days if day is not None else None
        if self.entity_description.device_class == SensorDeviceClass.MONETARY:
            options = self.coordinator.entry.options
            return self.coordinator.data.estimated_cost(
                self._source_key,
                options.get(CONF_PRICE_PER_M3),
                options.get(CONF_ANNUAL_FEE, 0.0),
                options.get(CONF_TARIFFS),
            )
        value = getattr(self.coordinator.data, self._source_key)
        if isinstance(value, DailyAverage):
            return value.litres_per_day
        if isinstance(value, PeriodChange):
            return value.percent
        return value.cubic_metres if isinstance(value, WeekSummary) else value

    @property
    def extra_state_attributes(self) -> dict[str, object] | None:
        """Distinguish Veolia's date from the time Home Assistant polled."""
        if self._source_key in FINANCE_KEYS:
            if self._source_key == "plan_total" and self.available:
                schedule = self.coordinator.finance_summary.get("schedule")
                if schedule is not None:
                    return {"schedule": schedule}
            if self._source_key in (
                "billed_price_year", "billed_price_previous_year", "billed_price_change",
                "invoiced_year", "billed_year",
            ):
                return self.coordinator.finance_summary.get(f"{self._source_key}_attributes")
            return None
        if self._source_key == "last_sync":
            return self.coordinator.sync_attributes
        if self._source_key in ("next_sync", "water_price"):
            return None
        data = self.coordinator.data
        if self._source_key in ("monthly", "yearly"):
            attrs = {"mois_reference": data.billing_month.isoformat()[:7]}
            if self._source_key == "yearly":
                attrs["mois_manquants"] = list(data.missing_months)
            return attrs
        if self._stale_period():
            return None
        if self._source_key in ADVANCED_UNITS:
            return data.advanced.get(self._source_key, (None, None))[1]
        if self._source_key.startswith("forecast_"):
            return {"date_releve": data.reading_date.isoformat()} if data.reading_date else None
        if self._source_key in AUDIT_UNITS:
            return data.audit.get(self._source_key + "_attributes")
        if self.entity_description.key == "reading_delay":
            return {"date_releve": data.reading_date.isoformat()} if data.reading_date else None
        value = getattr(data, self._source_key)
        if isinstance(value, DailyAverage):
            return {
                "debut_periode": value.start.isoformat(),
                "fin_periode": value.end.isoformat(),
                "jours_comptabilises": value.days,
            }
        if isinstance(value, PeriodChange):
            return {
                "debut_periode": value.start.isoformat(),
                "fin_periode": value.end.isoformat(),
                "debut_reference": value.previous_start.isoformat(),
                "fin_reference": value.previous_end.isoformat(),
                "jours_compares": value.days,
                "volume_actuel_l": value.current_litres if value.days else None,
                "volume_reference_l": value.previous_litres if value.days else None,
            }
        if isinstance(value, WeekSummary):
            return {
                "debut_semaine": value.start.isoformat(),
                "date_releve": value.last_reading.isoformat() if value.last_reading else None,
                "jours_comptabilises": value.days,
                "semaine_complete": value.days == 7,
            }
        day = {"index": data.index_date, "daily": data.reading_date}.get(self._source_key)
        return {"date_releve": day.isoformat()} if day else None
