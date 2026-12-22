"""Normalize Veolia readings without substituting zero for missing data."""

from calendar import isleap, monthrange
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from math import isfinite
from typing import Any


@dataclass(frozen=True, slots=True, repr=False)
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


@dataclass(frozen=True, slots=True, repr=False)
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


@dataclass(frozen=True, slots=True, repr=False)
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


def subscriptions(payload):
    """Keep distinct, complete account bindings. Ignore ambiguous duplicates."""
    found = {}
    ambiguous = set()
    for contact in payload.get("contacts") or []:
        for party in contact.get("tiers") or []:
            for item in party.get("abonnements") or []:
                number = item.get("id_abonnement")
                binding = (contact.get("id_contact"), party.get("id"), item.get("numero_compteur"))
                if not number or not all(binding):
                    continue
                key = str(number)
                if not key.isascii() or not key.replace("-", "").isalnum() or len(key) > 64:
                    continue
                if key in found and found[key] != binding:
                    ambiguous.add(key)
                found[key] = binding
    return {key: value for key, value in found.items() if key not in ambiguous}


ALERT_DEFAULTS = {
    "high_percent": 50,
    "leak_percent": 30,
    "leak_days": 3,
    "away_limit": 20,
}


def usage_alerts(volumes, latest, options):
    """Compare against an earlier baseline, excluding the whole suspect run."""
    settings = {**ALERT_DEFAULTS, **options}
    result = {}
    for key, length, percent in (
        ("high_usage", 1, settings["high_percent"]),
        ("suspected_leak", int(settings["leak_days"]), settings["leak_percent"]),
    ):
        attrs = {"jours_requis": length}
        result[key] = (None, attrs)
        if latest is None:
            continue
        start = latest - timedelta(days=length - 1)
        baseline = [volumes[d] for d in _days(start - timedelta(days=30), start - timedelta(days=1))
                    if d in volumes]
        attrs.update(date_releve=latest.isoformat(), jours_reference=len(baseline))
        if len(baseline) < 14 or not sum(baseline):
            continue
        limit = sum(baseline) / len(baseline) * (100 + percent) / 100
        attrs["seuil_l"] = round(limit, 2)
        days = list(_days(start, latest))
        if all(d in volumes for d in days):
            result[key] = (all(volumes[d] > limit for d in days), attrs)

    start, end = settings.get("away_start"), settings.get("away_end")
    attrs = {"seuil_l": settings["away_limit"]}
    result["away_usage"] = (False, attrs)
    if start and end:
        # Keep the absence window and individual dates in config entry options only.
        if latest is None or latest.isoformat() < start:
            result["away_usage"] = (None, attrs)
        else:
            last = min(latest, date.fromisoformat(end))
            days = list(_days(date.fromisoformat(start), last))
            excess = [d for d in days if d in volumes and volumes[d] > settings["away_limit"]]
            attrs["jours_depassement"] = len(excess)
            complete = all(d in volumes for d in days)
            result["away_usage"] = (True if excess else False if complete else None, attrs)
    return result


def advanced_statistics(volumes, latest, today, contract_start, totals, prior):
    """Keep record dates and sample sizes alongside each numeric state."""
    result = {}
    first = max(contract_start, date(today.year, 1, 1))
    complete = {m: v for m, v in totals.items()
                if m < today.month and date(today.year, m, 1) >= first}
    previous = month_start(today, 1)
    previous_total = (totals if previous.year == today.year else prior).get(previous.month)
    result["previous_month"] = (previous_total, {"mois": previous.isoformat()[:7]})
    if len(prior) == 12 and contract_start <= date(today.year - 1, 1, 1):
        result["previous_year"] = (round(sum(prior.values()), 6), {"annee": today.year - 1})
    matched = sorted(m for m in complete if m in prior and
                     date(today.year - 1, m, 1) >= contract_start)
    reference = sum(prior[m] for m in matched)
    current = sum(complete[m] for m in matched)
    result["year_change"] = (
        round((current / reference - 1) * 100, 2) if reference else None,
        {"mois_compares": matched, "volume_actuel_m3": round(current, 6),
         "volume_reference_m3": round(reference, 6)},
    )
    if complete:
        result["average_month"] = (
            round(sum(complete.values()) / len(complete), 3), {"mois_comptabilises": len(complete)}
        )
        for key, select in (("max_month", max), ("min_month", min)):
            m = select(sorted(complete), key=complete.get)
            result[key] = (complete[m], {"mois": f"{today.year}-{m:02}"})
    if latest is None:
        return result
    before = latest - timedelta(days=1)
    if before in volumes:
        result["previous_day"] = (volumes[before], {"date_releve": before.isoformat()})
        if volumes[before]:
            result["day_change"] = (
                round((volumes[latest] / volumes[before] - 1) * 100, 2),
                {"date_releve": latest.isoformat(), "date_reference": before.isoformat()},
            )
    window = _daily_average(volumes, latest, 90)
    result["average_90d"] = (window.litres_per_day, {
        "debut_periode": window.start.isoformat(), "fin_periode": latest.isoformat(),
        "jours_comptabilises": window.days,
    })
    days = sorted(d for d in volumes if first <= d <= latest)
    if not days:
        return result
    for key, select in (("max_day", max), ("min_day", min)):
        d = select(days, key=volumes.get)
        result[key] = (volumes[d], {"date_releve": d.isoformat()})
    for key, indices in (("average_weekday", range(5)), ("average_weekend", range(5, 7))):
        group = [d for d in days if d.weekday() in indices]
        if group:
            attrs = {"jours_comptabilises": len(group)}
            for i in indices:
                values = [volumes[d] for d in group if d.weekday() == i]
                if values:
                    attrs[f"jour_iso_{i + 1}_l"] = round(sum(values) / len(values), 2)
            result[key] = (round(sum(volumes[d] for d in group) / len(group), 2), attrs)
    if latest.month == today.month and totals.keys() == set(range(first.month, today.month + 1)):
        count = (latest - first).days + 1
        result["average_year"] = (
            round(sum(totals.values()) * 1000 / count, 2), {"jours_calendaires": count}
        )
    return result


def tariff_on(day, price, fee, history=None):
    """Resolve the latest inclusive ISO date, falling back to legacy options."""
    if history:
        stamp = day.isoformat()
        key = max((k for k in history if k <= stamp), default=None)
        if key:
            row = history[key]
            return row["price_per_m3"], row["annual_fee"]
    return price, fee


def _days(start, end):
    while start <= end:
        yield start
        start += timedelta(days=1)


def _daily_fee(day, fee):
    return Decimal(str(fee)) / (366 if isleap(day.year) else 365)


@dataclass(frozen=True, slots=True, repr=False)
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
    audit: dict[str, Any]
    missing_months: tuple[int, ...]
    daily_volumes: dict[date, float]
    month_totals: dict[int, float]
    advanced: dict

    def _dated_cost(self, period, start, end, price, fee, history):
        """Use official monthly volumes unless a price boundary needs daily data."""
        amount = Decimal(0)
        groups = {}
        for day in _days(start, end):
            rate, fixed = tariff_on(day, price, fee, history)
            amount += _daily_fee(day, fixed)
            groups.setdefault(day.month, {})[day] = Decimal(str(rate))
        for month, rates in groups.items():
            if period in ("monthly", "yearly", "previous_month"):
                total = (self.advanced["previous_month"][0] if period == "previous_month"
                         else self.month_totals.get(month))
                if total is None:
                    return None
                official = Decimal(str(total))
                if len(set(rates.values())) == 1:
                    amount += official * next(iter(rates.values()))
                    continue
                if not rates.keys() <= self.daily_volumes.keys():
                    return None
                litres = sum(Decimal(str(self.daily_volumes[d])) for d in rates)
                if abs(litres - official * 1000) > Decimal("0.000001"):
                    return None
            for day, rate in rates.items():
                if day in self.daily_volumes:
                    amount += Decimal(str(self.daily_volumes[day])) * rate / 1000
        return amount

    def forecasts(self, price: float | None, annual_fee: float, history=None) -> dict[str, float]:
        """Project official totals from the last published day, never poll time."""
        day = self.reading_date
        month = self.billing_month
        if day is None or day < self.contract_start or month_start(day) != month:
            return {}
        year_start = max(month.replace(month=1), self.contract_start)
        month_first = max(month, self.contract_start)
        month_end = month.replace(day=monthrange(day.year, day.month)[1])
        year_end = date(day.year, 12, 31)
        result = {}

        def project(period, start, end, total, daily_m3):
            remaining = daily_m3 * (end - day).days
            volume = Decimal(str(total)) + remaining
            result[f"forecast_{period}"] = round(float(volume), 6)
            result[f"forecast_{period}_remaining"] = round(float(remaining), 6)
            if price is None:
                return
            if history:
                amount = self._dated_cost(period + "ly", start, day, price, annual_fee, history)
                if amount is None:
                    return
                for future in _days(day + timedelta(days=1), end):
                    rate, fixed = tariff_on(future, price, annual_fee, history)
                    amount += daily_m3 * Decimal(str(rate)) + _daily_fee(future, fixed)
            else:
                fee = Decimal(str(annual_fee)) * ((end - start).days + 1)
                amount = volume * Decimal(str(price)) + fee / (366 if isleap(day.year) else 365)
            result[f"forecast_{period}_cost"] = float(
                amount.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            )
            if period == "year":
                result["forecast_average_cost"] = float(
                    (amount / (13 - start.month)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
                )

        if self.monthly is not None:
            rate = Decimal(str(self.monthly)) / ((day - month_first).days + 1)
            result["forecast_daily_average"] = round(float(rate * 1000), 2)
            project("month", month_first, month_end, self.monthly, rate)

        if self.yearly is not None:
            avg = self.average_30d
            if day == year_end:
                project("year", year_start, year_end, self.yearly, Decimal(0))
            elif avg and avg.end == day and avg.start >= self.contract_start and avg.days == 30:
                project("year", year_start, year_end, self.yearly, Decimal(str(avg.litres_per_day)) / 1000)
        return result

    def estimated_cost(
        self, period: str, price: float | None, annual_fee: float, history=None
    ) -> float | None:
        """Price the published volume and prorate the fee through the reading."""
        if price is None:
            return None
        end = self.reading_date
        if period == "weekly":
            if self.weekly is None:
                return None
            start = self.weekly.start
            end = self.weekly.last_reading
            volume = self.weekly.cubic_metres
        elif period == "previous_week":
            if self.previous_week is None or self.previous_week.days != 7:
                return None
            start = self.previous_week.start
            end = self.previous_week.last_reading
            volume = self.previous_week.cubic_metres
        elif period == "previous_month":
            start = month_start(self.billing_month, 1)
            end = self.billing_month - timedelta(days=1)
            volume = self.advanced["previous_month"][0]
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

        if history:
            amount = self._dated_cost(period, start, end, price, annual_fee, history)
            return None if amount is None else float(amount.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))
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


def restore_dates(recorded: dict[date, tuple[float, float]]) -> dict[date, tuple[float, float]]:
    """Undo 1.7.1's shift in local calendar days, including across DST."""
    return {day + timedelta(days=1): row for day, row in recorded.items()}


def _audit(today, start, totals, volumes, indexes, flags, conflicts, published, missing_months):
    """Reconcile the current calendar year through the latest daily volume."""
    one = timedelta(days=1)
    first = max(start, date(today.year, 1, 1))
    last = max(published, default=None)
    days = set()
    if last and last >= first:
        days = {first + one * n for n in range((last - first).days + 1)}
    gaps = days - volumes.keys()
    retained = gaps & published.keys()
    recovered, candidates = {}, {}
    for day in sorted(gaps):
        before, after = day - one, day + one
        if (before not in volumes or before not in indexes or after not in indexes
                or conflicts.intersection((before, day, after))):
            continue
        opening = round(indexes[before] * 1000 + volumes[before], 6)
        if day in indexes and round(indexes[day] * 1000, 6) != opening:
            continue
        value = round(indexes[after] * 1000 - opening, 6)
        if value < 0 or not isfinite(value):
            continue
        candidates[day.isoformat()] = value
        month = {d for d in days if d.month == day.month}
        if (day.month not in totals or month & gaps != {day}
                or conflicts & month or (day in published and published[day] != value)):
            continue
        remaining = round(totals[day.month] * 1000 - sum(volumes[d] for d in month - {day}), 6)
        if remaining == value:
            retained.discard(day)
            recovered[day] = value
    published.update(recovered)
    volumes.update(recovered)
    missing = days - published.keys()
    deltas = {}
    for m, total in totals.items():
        group = [d for d in published if d.year == today.year and d.month == m]
        if group:
            deltas[m] = round(sum(published[d] for d in group) - total * 1000, 6)
    expected = set(range(first.month, today.month + 1))
    annual = round(sum(deltas.values()), 6) if expected == deltas.keys() == totals.keys() else None
    reference = sum(totals.values()) * 1000
    # Do not signal a missing current month until its first reading arrives.
    missing_total = any(m < today.month or (last and last >= month_start(today)) for m in missing_months)
    issue = bool(missing_total or missing or conflicts or any(deltas.values()))
    latest = max(indexes, default=None)
    code = flags.get(latest)
    return {
        "month_delta": deltas.get(today.month),
        "year_delta": annual,
        "year_percent": round(100 * annual / reference, 3) if reference and annual is not None else None,
        "api_gaps": len(gaps) if days else None,
        "history_gaps": len(missing) if days else None,
        "consistency_problem": issue if issue or annual is not None else None,
        "index_quality": code,
        "index_quality_attributes": {
            "date_releve": latest.isoformat() if latest else None,
            "nombre_par_code": {c: list(flags.values()).count(c) for c in set(flags.values()) if c},
        },
        "api_gaps_attributes": {
            "publies": len(days - gaps),
            "conserves_l": {d.isoformat(): published[d] for d in sorted(retained)},
            "reconstitues_l": {d.isoformat(): v for d, v in recovered.items()},
            "estimations_index_l": candidates,
        },
        "history_gaps_attributes": {"dates": [d.isoformat() for d in sorted(missing)]},
    }


def snapshot_rows(daily: list[dict], monthly: list[dict]) -> dict[str, list[dict]]:
    """Keep only what parse_readings uses, never the provider's other fields."""
    def volumes(row, *keys):
        return {
            key: {unit: value for unit in ("m3", "litre")
                  if (value := _number(row[key].get(unit))) is not None}
            for key in keys if isinstance(row.get(key), dict)
        }

    rows = []
    for row in daily:
        kept = {"date_releve": str(row.get("date_releve"))[:10], **volumes(row, "index", "consommation")}
        if (flag := row.get("fiabilite_index")) is not None:
            kept["fiabilite_index"] = str(flag)[:13]
        rows.append(kept)
    totals = []
    for row in monthly:
        try:
            totals.append({"annee": int(row["annee"]), "mois": int(row["mois"]), **volumes(row, "consommation")})
        except (KeyError, TypeError, ValueError, OverflowError):
            continue
    return {"daily": rows, "monthly": totals}


def parse_readings(
    daily: list[dict], monthly: list[dict], start: date, today: date,
    *, contract_start: date, recorded: dict[date, tuple[float, float]] | None = None,
) -> tuple[MeterData, dict[date, float]]:
    """Keep the latest valid published values, including genuine zeroes."""
    volumes: dict[date, float] = {}
    indexes: dict[date, float] = {}
    flags, conflicts = {}, set()
    for row in daily:
        try:
            reading_day = date.fromisoformat(str(row.get("date_releve"))[:10])
        except ValueError:
            continue
        if not start <= reading_day <= today:
            continue
        if (index := _volume(row, "index", "m3")) is not None:
            if reading_day in indexes and indexes[reading_day] != index:
                conflicts.add(reading_day)
            raw = row.get("fiabilite_index")
            code = str(raw) if raw is not None else ""
            flags[reading_day] = code if code.isalnum() and len(code) <= 12 else None
            indexes[reading_day] = index
        if (volume := _volume(row, "consommation", "litre")) is not None:
            if reading_day in volumes and volumes[reading_day] != volume:
                conflicts.add(reading_day)
            volumes[reading_day] = volume

    first_month = max(contract_start, today.replace(month=1, day=1)).month
    totals: dict[int, float] = {}
    prior: dict[int, float] = {}
    for row in monthly:
        try:
            year, month = int(row["annee"]), int(row["mois"])
        except (KeyError, TypeError, ValueError, OverflowError):
            continue
        if year == today.year - 1 and 1 <= month <= 12:
            if (value := _volume(row, "consommation", "m3")) is not None:
                prior[month] = value
            continue
        if year != today.year or not first_month <= month <= today.month:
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
    missing_months = tuple(m for m in range(first_month, today.month + 1) if m not in totals)
    audit = _audit(today, start, totals, volumes, indexes, flags, conflicts, published, missing_months)
    latest = max(published, default=None)
    last_volume_reading = latest if volumes else None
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
        if month_start(latest) == month_start(today):
            monthly_change = _period_change(
                history, latest, month_start(latest), previous_month
            )
        average_7d = _daily_average(history, latest, 7)
        average_30d = _daily_average(history, latest, 30)
    return MeterData(
        advanced=advanced_statistics(published, last_volume_reading, today, contract_start, totals, prior),
        daily_volumes=published,
        month_totals=totals,
        missing_months=missing_months,
        audit=audit,
        contract_start=contract_start,
        billing_month=month_start(today),
        index=indexes[last_index] if last_index else None,
        index_date=last_index,
        daily=published[last_volume_reading] if last_volume_reading else None,
        reading_date=last_volume_reading,
        weekly=weekly,
        previous_week=previous_week,
        monthly=totals.get(today.month),
        yearly=round(sum(totals.values()), 6) if totals and not missing_months else None,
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
    history=None,
) -> list[tuple[date, float, float]]:
    """Reprice a calendar window without resetting the sum of earlier costs."""
    if not volumes or (last := max(volumes)) < start:
        return []
    baseline = max((day for day in previous if day < start), default=None)
    running = Decimal(str(previous[baseline][1])) if baseline else Decimal(0)
    changes = []
    day = start
    while day <= last:
        # A gap incurs only the fixed charge until the volume is published.
        rate, fee = tariff_on(day, price, annual_fee, history)
        amount = _daily_fee(day, fee)
        if day in volumes:
            amount += Decimal(str(volumes[day])) * Decimal(str(rate)) / 1000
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
