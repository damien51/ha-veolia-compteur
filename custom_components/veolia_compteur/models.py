"""Normalize Veolia readings without substituting zero for missing data."""

from calendar import isleap
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from math import isfinite
from typing import Any


@dataclass(frozen=True, slots=True)
class WeekSummary:
    """One Monday-to-Sunday period, including only published readings."""

    start: date
    last_reading: date | None
    days: int
    cubic_metres: float | None


def _week_summary(volumes: dict[date, float], monday: date) -> WeekSummary:
    """Count a genuine zero as a reading, but leave an empty week unknown."""
    days = [monday + timedelta(days=offset) for offset in range(7)]
    reported = [day for day in days if day in volumes]
    return WeekSummary(
        start=monday,
        last_reading=reported[-1] if reported else None,
        days=len(reported),
        cubic_metres=(
            round(sum(volumes[day] for day in reported) / 1000, 6)
            if reported else None
        ),
    )


@dataclass(frozen=True, slots=True)
class DailyAverage:
    """Mean over published days in a fixed calendar window."""

    start: date
    end: date
    days: int
    litres_per_day: float


def _daily_average(volumes: dict[date, float], latest: date, length: int) -> DailyAverage:
    """The last published day is always included, even when it reads zero."""
    start = latest - timedelta(days=length - 1)
    values = [value for day, value in volumes.items() if start <= day <= latest]
    return DailyAverage(start, latest, len(values), round(sum(values) / len(values), 2))


@dataclass(frozen=True, slots=True)
class PeriodChange:
    """Compare corresponding weekdays or calendar dates, in litres."""

    start: date
    end: date
    previous_start: date
    previous_end: date
    days: int
    current_litres: float
    previous_litres: float

    @property
    def percent(self) -> float | None:
        """A missing or zero reference cannot define a percentage."""
        if not self.previous_litres:
            return None
        return round((self.current_litres / self.previous_litres - 1) * 100, 2)


def _period_change(
    volumes: dict[date, float], latest: date, start: date, previous_start: date
) -> PeriodChange:
    """Stop at the shorter period and skip gaps on both sides of each pair."""
    length = min((latest - start).days + 1, (start - previous_start).days)
    current = previous = 0.0
    count = 0
    for offset in range(length):
        delta = timedelta(days=offset)
        day, reference = start + delta, previous_start + delta
        if day in volumes and reference in volumes:
            current += volumes[day]
            previous += volumes[reference]
            count += 1
    last_offset = timedelta(days=length - 1)
    return PeriodChange(
        start, start + last_offset, previous_start, previous_start + last_offset,
        count, round(current, 6), round(previous, 6),
    )


@dataclass(frozen=True, slots=True)
class MeterData:
    """Current values, with separate dates for the volume and the meter index."""

    contract_start: date
    billing_month: date
    index: float | None
    index_date: date | None
    daily: float | None
    reading_date: date | None
    weekly: WeekSummary | None
    previous_week: WeekSummary | None
    monthly: float | None
    yearly: float | None
    weekly_change: PeriodChange | None
    monthly_change: PeriodChange | None
    average_7d: DailyAverage | None
    average_30d: DailyAverage | None

    def estimated_cost(
        self, period: str, price: float | None, annual_fee: float
    ) -> float | None:
        """Price the published volume and prorate the fee through the reading."""
        if price is None:
            return None
        # Veolia publishes the reading taken on D; its volume covers day D-1.
        end = (
            self.reading_date - timedelta(days=1)
            if self.reading_date is not None else None
        )
        if period == "weekly":
            if self.weekly is None:
                return None
            start = self.weekly.start
            end = self.weekly.last_reading
            volume = self.weekly.cubic_metres
        elif period == "daily":
            start = end
            volume = self.daily
        elif period == "monthly":
            start = self.billing_month
            volume = self.monthly
        elif period == "yearly":
            start = self.billing_month.replace(month=1)
            volume = self.yearly
        else:
            raise ValueError(f"Unknown cost period: {period}")
        if volume is None or start is None or end is None:
            return None
        start = max(start, self.contract_start)
        if end < start:
            # The first reading of the calendar month/year has not arrived yet.
            return None

        cubic_metres = Decimal(str(volume))
        if period == "daily":
            cubic_metres /= 1000
        amount = cubic_metres * Decimal(str(price))
        # A Monday-to-Sunday period may span two different year lengths.
        for year in range(start.year, end.year + 1):
            first = max(start, date(year, 1, 1))
            last = min(end, date(year, 12, 31))
            days = (last - first).days + 1
            amount += Decimal(str(annual_fee)) * days / (366 if isleap(year) else 365)
        return float(amount.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def _number(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (ValueError, TypeError, OverflowError):
        return None
    return number if isfinite(number) and number >= 0 else None


def _volume(row: dict, key: str, unit: str) -> float | None:
    fields = row.get(key)
    if not isinstance(fields, dict):
        return None
    if (value := _number(fields.get(unit))) is not None:
        return value
    other, factor = ("m3", 1000) if unit == "litre" else ("litre", 0.001)
    value = _number(fields.get(other))
    return round(value * factor, 6) if value is not None else None


def month_start(day: date, months_back: int = 0) -> date:
    """Return a calendar month boundary across year changes."""
    year, month = divmod(day.year * 12 + day.month - 1 - months_back, 12)
    return date(year, month + 1, 1)


def parse_readings(
    daily: list[dict], monthly: list[dict], start: date, today: date,
    *, contract_start: date, recorded: dict[date, tuple[float, float]] | None = None,
) -> tuple[MeterData, dict[date, float]]:
    """Keep the latest valid published values, including genuine zeroes."""
    volumes: dict[date, float] = {}
    indexes: dict[date, float] = {}
    last_volume_reading: date | None = None
    for row in daily:
        try:
            reading_day = date.fromisoformat(str(row.get("date_releve"))[:10])
        except ValueError:
            continue
        if not start <= reading_day <= today:
            continue
        if (index := _volume(row, "index", "m3")) is not None:
            indexes[reading_day] = index
        # The row dated D is the reading taken on D: the volume it carries was
        # consumed on D-1. This matches Veolia's monthly totals and lets the
        # daily statistics fall on the calendar day of actual consumption.
        consumption_day = reading_day - timedelta(days=1)
        if not start <= consumption_day <= today:
            continue
        if (volume := _volume(row, "consommation", "litre")) is not None:
            volumes[consumption_day] = volume
            if last_volume_reading is None or reading_day > last_volume_reading:
                last_volume_reading = reading_day

    totals: dict[int, float] = {}
    for row in monthly:
        try:
            year, month = int(row["annee"]), int(row["mois"])
        except (KeyError, TypeError, ValueError, OverflowError):
            continue
        if year != today.year or not 1 <= month <= today.month:
            continue
        if (value := _volume(row, "consommation", "m3")) is not None:
            totals[month] = value

    last_index = max(indexes, default=None)
    # Keep previously published days if a response omits them temporarily.
    # Fresh corrections replace the old volume; never add a cumulative sum.
    published = {
        day: litres for day, (litres, _) in (recorded or {}).items()
        if start <= day <= today
    }
    published.update(volumes)
    latest = max(published, default=None)
    weekly = previous_week = None
    weekly_change = monthly_change = None
    average_7d = average_30d = None
    if latest is not None:
        monday = latest - timedelta(days=latest.weekday())
        weekly = _week_summary(published, monday)
        previous_week = _week_summary(published, monday - timedelta(weeks=1))
        # The previous month can start before the 35-day API refresh window.
        # Use previously imported daily states (not cumulative sums) for it.
        previous_month = month_start(latest, 1)
        history = {
            day: litres for day, (litres, _) in (recorded or {}).items()
            if min(previous_month, latest - timedelta(days=29)) <= day < start
        }
        history.update(published)
        weekly_change = _period_change(
            history, latest, monday, monday - timedelta(weeks=1)
        )
        monthly_change = _period_change(
            history, latest, month_start(latest), previous_month
        )
        average_7d = _daily_average(history, latest, 7)
        average_30d = _daily_average(history, latest, 30)
    return MeterData(
        contract_start=contract_start,
        billing_month=month_start(today),
        index=indexes[last_index] if last_index else None,
        index_date=last_index,
        daily=(
            volumes[last_volume_reading - timedelta(days=1)]
            if last_volume_reading is not None else None
        ),
        reading_date=last_volume_reading,
        weekly=weekly,
        previous_week=previous_week,
        monthly=totals.get(today.month),
        yearly=round(sum(totals.values()), 6) if totals else None,
        weekly_change=weekly_change,
        monthly_change=monthly_change,
        average_7d=average_7d,
        average_30d=average_30d,
    ), volumes


def cost_updates(
    previous: dict[date, tuple[float, float]],
    volumes: dict[date, float],
    start: date,
    price: float,
    annual_fee: float,
) -> list[tuple[date, float, float]]:
    """Reprice a calendar window without resetting the sum of earlier costs."""
    if not volumes or (last := max(volumes)) < start:
        return []
    baseline = max((day for day in previous if day < start), default=None)
    running = Decimal(str(previous[baseline][1])) if baseline else Decimal(0)
    per_litre = Decimal(str(price)) / 1000
    fee = Decimal(str(annual_fee))
    changes = []
    day = start
    while day <= last:
        # A gap incurs only the fixed charge until the volume is published.
        amount = fee / (366 if isleap(day.year) else 365)
        if day in volumes:
            amount += Decimal(str(volumes[day])) * per_litre
        running += amount
        # Do not accumulate a full year of daily rounding errors.
        state, total = round(float(amount), 8), round(float(running), 8)
        if previous.get(day) != (state, total):
            changes.append((day, state, total))
        day += timedelta(days=1)
    return changes


def statistics_updates(
    previous: dict[date, tuple[float, float]], volumes: dict[date, float]
) -> list[tuple[date, float, float]]:
    """Merge a partial reread and carry corrections through subsequent totals.

    Previous rows contain (litres for the day, cumulative litres). Preserve the
    sum before the retained window and never invent a value for a missing day.
    """
    if not volumes:
        return []
    running = 0.0
    if previous:
        first_volume, first_sum = previous[min(previous)]
        running = round(first_sum - first_volume, 6)
    merged = {day: values[0] for day, values in previous.items()}
    merged.update(volumes)
    changes = []
    for day, litres in sorted(merged.items()):
        running = round(running + litres, 6)
        if previous.get(day) != (litres, running):
            changes.append((day, litres, running))
    return changes
