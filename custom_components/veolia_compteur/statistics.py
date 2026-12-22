"""Home Assistant long-term statistics for the actual days of consumption."""

from datetime import date, timedelta

from homeassistant.components.recorder import get_instance
from homeassistant.components.recorder.models import (
    StatisticData,
    StatisticMeanType,
    StatisticMetaData,
)
from homeassistant.components.recorder.statistics import (
    async_add_external_statistics,
    clear_statistics_range,
    get_last_statistics,
)
from homeassistant.const import UnitOfVolume
from homeassistant.core import HomeAssistant, callback
from homeassistant.util import dt as dt_util, slugify
from homeassistant.util.unit_conversion import VolumeConverter

from .const import DOMAIN, NAME
from .models import cost_updates, statistics_updates


def statistic_id(subscription: str) -> str:
    """Use a stable source independent of the UI config entry ID."""
    return f"{DOMAIN}:eau_{slugify(subscription)}"


def cost_statistic_id(subscription: str) -> str:
    """Name the cost statistic matching the subscription's volume source."""
    return f"{DOMAIN}:cout_{slugify(subscription)}"


def _volume_metadata(subscription: str) -> StatisticMetaData:
    """Describe the daily volume statistic for one subscription."""
    return StatisticMetaData(
        has_sum=True,
        mean_type=StatisticMeanType.NONE,
        name=f"{NAME} {subscription} — Consommation d’eau",
        source=DOMAIN,
        statistic_id=statistic_id(subscription),
        unit_class=VolumeConverter.UNIT_CLASS,
        unit_of_measurement=UnitOfVolume.LITERS,
    )


def _cost_metadata(subscription: str) -> StatisticMetaData:
    """Describe the daily cost statistic for one subscription."""
    return StatisticMetaData(
        has_sum=True,
        mean_type=StatisticMeanType.NONE,
        name=f"{NAME} {subscription} — Coût de l’eau",
        source=DOMAIN,
        statistic_id=cost_statistic_id(subscription),
        unit_class=None,
        unit_of_measurement="EUR",
    )


async def async_previous(
    hass: HomeAssistant, source: str
) -> dict[date, tuple[float, float]]:
    """Keep enough previous daily rows to cover a full year and its baseline."""
    result = await get_instance(hass).async_add_executor_job(
        get_last_statistics, hass, 400, source, False, {"state", "sum"}
    )
    return {
        dt_util.as_local(dt_util.utc_from_timestamp(row["start"])).date(): (
            row["state"], row["sum"]
        )
        for row in result.get(source, [])
        if row.get("state") is not None and row.get("sum") is not None
    }


async def async_restore_dates(hass, subscription, previous, merged):
    """Upsert corrected points and remove only dates left empty by the shift."""
    source = statistic_id(subscription)
    recorder = get_instance(hass)
    for day in previous.keys() - merged.keys():
        await recorder.async_add_executor_job(
            clear_statistics_range, recorder, [source],
            dt_util.start_of_local_day(day),
            dt_util.start_of_local_day(day + timedelta(days=1)),
        )
    # Recorder processes its import queue after startup. Never wait for it here.
    async_store(hass, subscription, {}, merged)


@callback
def async_store(
    hass: HomeAssistant,
    subscription: str,
    previous: dict[date, tuple[float, float]],
    volumes: dict[date, float],
) -> None:
    """Submit changes through Recorder, at local midnight including DST."""
    updates = statistics_updates(previous, volumes)
    if not updates:
        return
    _submit(hass, _volume_metadata(subscription), updates)


async def async_store_costs(
    hass: HomeAssistant,
    subscription: str,
    volumes: dict[date, float],
    start: date,
    price: float,
    annual_fee: float,
    history=None,
    *,
    rewrite: bool = False,
) -> None:
    """Use daily readings, including unchanged ones on the initial cost import."""
    source = cost_statistic_id(subscription)
    previous = await async_previous(hass, source)
    if rewrite:
        # Recorder may still have older prices queued, so stored rows prove nothing.
        # It writes in order: resubmit the window and keep only the earlier totals.
        previous = {day: row for day, row in previous.items() if day < start}
    updates = cost_updates(previous, volumes, start, price, annual_fee, history)
    if not updates:
        return
    _submit(hass, _cost_metadata(subscription), updates)


@callback
def _submit(
    hass: HomeAssistant,
    metadata: StatisticMetaData,
    updates: list[tuple[date, float, float]],
) -> None:
    """Align the volume and cost with the same local calendar day."""
    points = [
        StatisticData(start=dt_util.start_of_local_day(day), state=value, sum=total)
        for day, value, total in updates
    ]
    async_add_external_statistics(hass, metadata, points)
