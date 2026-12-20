"""Home Assistant long-term statistics for the actual days of consumption."""

from datetime import date

from homeassistant.components.recorder import get_instance
from homeassistant.components.recorder.models import (
    StatisticData,
    StatisticMeanType,
    StatisticMetaData,
)
from homeassistant.components.recorder.statistics import (
    async_add_external_statistics,
    get_last_statistics,
)
from homeassistant.const import UnitOfVolume
from homeassistant.core import HomeAssistant, callback
from homeassistant.util import dt as dt_util, slugify
from homeassistant.util.unit_conversion import VolumeConverter

from .const import DOMAIN, NAME
from .models import statistics_updates


def statistic_id(subscription: str) -> str:
    """Use a stable source independent of the UI config entry ID."""
    return f"{DOMAIN}:eau_{slugify(subscription)}"


async def async_previous(
    hass: HomeAssistant, subscription: str
) -> dict[date, tuple[float, float]]:
    """Keep enough previous daily rows to cover a full year and its baseline."""
    source = statistic_id(subscription)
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
    metadata = StatisticMetaData(
        has_sum=True,
        mean_type=StatisticMeanType.NONE,
        name=f"{NAME} {subscription} — Consommation d’eau",
        source=DOMAIN,
        statistic_id=statistic_id(subscription),
        unit_class=VolumeConverter.UNIT_CLASS,
        unit_of_measurement=UnitOfVolume.LITERS,
    )
    points = [
        StatisticData(
            start=dt_util.start_of_local_day(day), state=litres, sum=total
        )
        for day, litres, total in updates
    ]
    async_add_external_statistics(hass, metadata, points)
