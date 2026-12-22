"""Allowlisted financial data for one Veolia subscription. No document references."""

from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal, ROUND_HALF_UP, localcontext
from itertools import pairwise
import re

from .models import _daily_fee, tariff_on

CENT = Decimal("0.01")
ISSUE_WINDOW = 7
COMPARISON_WINDOW = 7
PRICE_MATCHES = (
    "confirmed", "estimated", "no_period", "no_volume", "no_invoice",
    "ambiguous", "conflict", "credit", "outside_window",
)
FORECAST_SOURCES = (
    "manual", "no_base", "no_match", "missing_fee", "invalid_rate",
    "stale", "dated", "confirmed_bill", "estimated_bill",
)


def _day(value) -> date:
    if not isinstance(value, str) or len(value) > 40:
        raise ValueError
    if re.fullmatch(r"\d{2}/\d{2}/\d{4}", value):
        day, month, year = value.split("/")
        return date(int(year), int(month), int(day))
    if not re.match(r"^\d{4}-\d{2}-\d{2}(?:$|[T ])", value):
        raise ValueError
    # These are contractual calendar dates, not instants in the HA time zone.
    return datetime.fromisoformat(value).date()


def _number(value, *, money=False, signed=False) -> Decimal:
    if type(value) not in (int, float, str):
        raise ValueError
    text = str(value).strip().replace(",", ".")
    if not re.fullmatch(r"-?\d{1,12}(?:\.\d{1,9})?", text):
        raise ValueError
    result = Decimal(text)
    if (not signed and result < 0) or (money and result != result.quantize(CENT)):
        raise ValueError
    return result


def _rows(data, limit=1000):
    if not isinstance(data, list) or len(data) > limit or any(not isinstance(r, dict) for r in data):
        raise ValueError
    return data


@dataclass(frozen=True, slots=True, repr=False)
class Invoice:
    issued: date
    amount: Decimal
    start: date | None
    end: date | None


@dataclass(frozen=True, slots=True, repr=False)
class Ignored:
    """An invoice left out of the figures. Without an issue date it may affect any of them."""
    issued: date | None
    closed: date | None  # Earliest end of the period it may bill.

    def may_price(self, year) -> bool:
        if self.issued is None:
            return True
        first, last = sorted((self.closed.year, self.issued.year))
        return first <= year <= last


class Invoices(tuple):
    """Readable invoices by issue date, along with those that had to be left out."""

    ignored: tuple[Ignored, ...]

    def __new__(cls, items=(), ignored=()):
        self = super().__new__(cls, items)
        self.ignored = tuple(ignored)
        return self


@dataclass(frozen=True, slots=True, repr=False)
class Period:
    end: date
    start: date | None
    volume: Decimal
    index: Decimal | None


@dataclass(frozen=True, slots=True, repr=False)
class Instalment:
    day: date
    amount: Decimal
    status: str


def _invoice(row) -> Invoice:
    return Invoice(
        _day(row.get("date_emission")),
        _number(row.get("montant_facture_ttc"), money=True, signed=True),
        _day(row["date_facturation_precedente"]) if row.get("date_facturation_precedente") else None,
        _day(row["date_facturation"]) if row.get("date_facturation") else None,
    )


def _before(day, days) -> date:
    return date.fromordinal(max(1, day.toordinal() - days))


def _ignored(row) -> Ignored:
    """Keep the dates that tell which results the invoice could have changed."""
    try:
        issued = _day(row.get("date_emission"))
    except ValueError:
        return Ignored(None, None)
    try:
        end = _day(row["date_facturation"]) if row.get("date_facturation") else None
    except ValueError:
        return Ignored(issued, _before(issued, 366))
    return Ignored(issued, end or _before(issued, ISSUE_WINDOW))


def _doubtful(items) -> Ignored:
    """One document whose readable versions cannot be told apart or disagree."""
    if len({item.issued for item in items}) > 1:
        return Ignored(None, None)
    return Ignored(items[0].issued, min(item.end or _before(item.issued, ISSUE_WINDOW) for item in items))


def invoices(data) -> Invoices:
    """Keep actual water invoices only. Discard temporary deduplication keys."""
    versions = defaultdict(set)
    anonymous, ignored, result = [], [], []
    for row in _rows(data):
        if row.get("code_document") != "CFAEAU":
            continue
        try:
            item = _invoice(row)
        except ValueError:
            ignored.append(_ignored(row))
            continue
        key = row.get("cle_document")
        if isinstance(key, str) and key.strip():
            versions[key].add(item)
        else:
            anonymous.append(item)
    for items in versions.values():
        if len(items) == 1:
            result.extend(items)
        else:
            ignored.append(_doubtful(list(items)))
    # Equal details are distinguishable only if both documents have a key.
    known = set(result)
    for item in anonymous:
        if item in known:
            ignored.append(_doubtful([item]))
        else:
            known.add(item)
            result.append(item)
    return Invoices(sorted(result, key=lambda item: item.issued), ignored)


def periods(data) -> tuple[Period, ...]:
    by_end = {}
    for row in _rows(data):
        end = _day(row.get("date_facturation"))
        start = _day(row["date_facturation_precedente"]) if row.get("date_facturation_precedente") else None
        volume = row.get("volume_facture_eau")
        if not isinstance(volume, dict) or (start and start >= end):
            raise ValueError
        m3 = (_number(volume["m3"]) if volume.get("m3") is not None
              else _number(volume.get("litre")) / 1000)
        index = row.get("index_facture")
        item = Period(end, start, m3, _number(index) if index not in (None, "") else None)
        if end in by_end and by_end[end] != item:
            raise ValueError
        by_end[end] = item
    return tuple(by_end[day] for day in sorted(by_end))


def plan(data) -> tuple[Instalment, ...]:
    if not isinstance(data, dict):
        raise ValueError
    result = {}
    for row in _rows(data.get("prelevements_echeancier"), 72):
        day = _day(row.get("date"))
        raw = row.get("etat_prelevement")
        status = raw.strip().lower() if isinstance(raw, str) else ""
        if status in ("cancelled", "canceled", "rejected", "failed"):
            status = "excluded"
        elif status != "paid":
            status = "unconfirmed"
        item = Instalment(day, _number(row.get("montant"), money=True), status)
        if day in result and result[day] != item:
            raise ValueError
        result[day] = item
    return tuple(result[day] for day in sorted(result))


def _schedule(items, today):
    active = [item for item in items if item.status != "excluded"]
    # Veolia can flag an instalment as paid before its debit date: it stays upcoming until then.
    paid = [item for item in active if item.status == "paid" and item.day <= today]
    future = [item for item in active if item.day > today or (item.day == today and item.status != "paid")]
    total = sum((item.amount for item in active), Decimal(0))
    confirmed = sum((item.amount for item in paid), Decimal(0))
    common = Counter(item.amount for item in active).most_common(2)
    usual = common[0][0] if common and (len(common) == 1 or common[0][1] > common[1][1]) else None
    return {
        "plan_active": bool(future),
        "usual_payment": usual,
        "next_payment": future[0].amount if future else None,
        "next_payment_date": future[0].day if future else None,
        "last_payment": paid[-1].amount if paid else None,
        "last_payment_date": paid[-1].day if paid else None,
        "plan_total": total if active else None,
        "plan_paid": confirmed if active else None,
        "plan_future": sum((item.amount for item in future), Decimal(0)) if active else None,
        "plan_count": len(active),
        "future_count": len(future),
        "plan_progress": round(100 * confirmed / total, 2) if total else None,
        "plan_end": active[-1].day if active else None,
        "schedule": [
            {"date": item.day.isoformat(), "amount": float(item.amount),
             "status": "upcoming" if item in future else item.status}
            for item in items
        ],
    }


def _latest_match(periods, bills, today):
    """Only estimate when the last document and last period are mutually unique."""
    if not periods or not periods[-1].start:
        return "no_period", None
    last = periods[-1]
    if not last.volume:
        return "no_volume", None
    if not bills:
        return "no_invoice", None
    # An unreadable document could compete with the match, or be the right one.
    since = min(last.end, bills[-1].issued)
    if any(i.issued is None or max(i.issued, i.closed) >= since for i in bills.ignored):
        return "no_invoice", None
    if last.end > today or bills[-1].issued > today:
        return "conflict", None
    if len(periods) > 1 and periods[-2].end > last.start:
        return "ambiguous", None
    exact = [b for b in bills if (b.start, b.end) == (last.start, last.end)]
    if len(exact) > 1:
        return "ambiguous", None
    if exact:
        bill = exact[0]
        # A later adjustment or a second document naming the same end date
        # makes the latest invoice unsafe to use for a forward projection.
        if any(b is not bill and (
            b.issued >= bill.issued or b.end == last.end
            or (not b.end and b.issued >= last.end)
        ) for b in bills):
            return "ambiguous", None
        return ("confirmed", bill) if bill.amount > 0 else ("credit", None)
    bill = bills[-1]
    if bill.amount <= 0:
        return "credit", None
    if (bill.start and bill.start != last.start) or (bill.end and bill.end != last.end):
        return "conflict", None
    if not 0 <= (bill.issued - last.end).days <= ISSUE_WINDOW:
        return "outside_window", None
    if any(b.issued >= last.end or b.end == last.end for b in bills[:-1]):
        return "ambiguous", None
    if len(periods) > 1 and (bill.issued - periods[-2].end).days <= ISSUE_WINDOW:
        return "ambiguous", None
    return "estimated", bill


def _annual_matches(periods, bills):
    """Resolve each invoice once, across year boundaries, before grouping by year."""
    by_end = {p.end.toordinal(): p for p in periods}
    matches = {}
    issues = {}
    for bill in bills:
        # Explicit boundaries take precedence even when processing took over a week.
        period = by_end.get(bill.end.toordinal()) if bill.end else None
        exact = bool(period and period.start and period.start == bill.start)
        if not exact:
            candidates = [
                p for delay in range(ISSUE_WINDOW + 1)
                if (p := by_end.get(bill.issued.toordinal() - delay)) is not None
                and (not bill.end or bill.end == p.end)
                and (not bill.start or not p.start or bill.start == p.start)
            ]
            if not candidates:
                issues.setdefault((bill.end or bill.issued).year, "unmatched")
                continue
            if len(candidates) > 1:
                for candidate in candidates:
                    issues[candidate.end.year] = "ambiguous"
                continue
            period = candidates[0]
        if period.end in matches:
            issues[period.end.year] = "ambiguous"
        else:
            matches[period.end] = (bill, exact)
    return matches, issues


def _comparison_quality(current, previous):
    """Compare equivalent billing cycles, allowing small calendar shifts."""
    if len(current) != len(previous):
        return "unavailable"
    quality = "confirmed"
    for (start, end), (old_start, old_end) in zip(current, previous, strict=True):
        if not start or not old_start:
            return "unavailable"
        if abs(((end - start) - (old_end - old_start)).days) > COMPARISON_WINDOW:
            return "unavailable"
        for day, old_day in ((start, old_start), (end, old_end)):
            try:
                anniversary = old_day.replace(year=old_day.year + 1)
            except ValueError:  # February 29
                anniversary = date(old_day.year + 1, 2, 28)
                quality = "estimated"
            if abs((day - anniversary).days) > COMPARISON_WINDOW:
                return "unavailable"
            if day != anniversary:
                quality = "estimated"
    return quality


def _comparable_totals(today, rows):
    """Match all current cycles to the same cycles at the start of last year."""
    unavailable = {"reliability": "unavailable", "reason": "different_periods"}
    current, previous = rows
    if not current or len(previous) < len(current):
        return unavailable
    for group in rows:
        if any(not start or not end or start >= end or end > today or value < 0
               for start, end, value, _ in group):
            return unavailable
        group.sort(key=lambda row: row[1])
        if any(a[1] > b[0] for a, b in pairwise(group)):
            return unavailable
    reference = previous[:len(current)]
    if previous[-1][1] > current[0][0]:
        return unavailable
    quality = _comparison_quality(
        [(start, end) for start, end, _, _ in current],
        [(start, end) for start, end, _, _ in reference],
    )
    baseline = sum(row[2] for row in reference)
    if quality == "unavailable" or not baseline:
        return unavailable
    if any(row[3] for row in current + reference):
        quality = "estimated"
    return {
        "reliability": quality, "periods": len(current), "reference_year": today.year - 1,
        "reference_total": float(baseline),
    }


def _calendar_totals(today, periods, bills, results, matches):
    """Keep the original calendar totals; derive indicative ratios separately."""
    averages = {}
    by_bill = {matches[p.end][0]: p for p in periods if p.end in matches}
    invoice_cycles, volume_cycles = [], []
    incomplete = False
    for year, suffix in ((today.year, "year"), (today.year - 1, "previous_year")):
        documents = [bill for bill in bills if bill.issued.year == year]
        readings = [period for period in periods if period.end.year == year]
        cycles = []
        for bill in documents:
            period = by_bill.get(bill)
            start = bill.start or (period.start if period else None)
            end = bill.end or (period.end if period else None)
            if bill.issued > today or (end and bill.issued < end):
                start = None
            cycles.append((start, end, bill.amount, not (bill.start and bill.end)))
        invoice_cycles.append(cycles)
        volume_cycles.append([(p.start, p.end, p.volume, False) for p in readings])
        if any(i.issued is None or i.issued.year == year for i in bills.ignored):
            incomplete = True
        elif documents:
            results[f"invoiced_{suffix}"] = sum(bill.amount for bill in documents)
        if readings:
            results[f"billed_{suffix}"] = sum(period.volume for period in readings)
        if f"invoiced_{suffix}" not in results or not readings:
            continue
        if any(b.amount <= 0 or b.issued > today or (b.end and b.end > today)
               or (b.start and b.end and b.start >= b.end) for b in documents):
            continue
        if any(p.volume <= 0 or p.end > today for p in readings):
            continue
        averages[year] = results[f"invoiced_{suffix}"] / results[f"billed_{suffix}"]
    results["invoiced_year_attributes"] = (
        {"reliability": "unavailable", "reason": "ignored_invoice"} if incomplete
        else _comparable_totals(today, invoice_cycles)
    )
    if bills.ignored:
        results["invoiced_year_attributes"]["ignored_invoices"] = len(bills.ignored)
    results["billed_year_attributes"] = _comparable_totals(today, volume_cycles)
    return averages


def _annual_prices(today, periods, bills):
    """Prefer unique matches; use calendar totals only for missing matches."""
    periods = periods or ()
    bills = Invoices() if bills is None else bills
    matches, issues = _annual_matches(periods, bills)
    grouped = defaultdict(list)
    previous_end = None
    for period in periods:
        year = period.end.year
        match = matches.get(period.end)
        start = period.start or (match[0].start if match else None)
        if period.end > today or (start and start >= period.end):
            issues[year] = "invalid_dates"
        elif start and previous_end and start < previous_end:
            issues[year] = "ambiguous"
        elif period.volume <= 0:
            issues[year] = "non_positive"
        if match is None:
            issues.setdefault(year, "unmatched")
        else:
            bill, exact = match
            if bill.issued > today:
                issues[year] = "invalid_dates"
            elif bill.amount <= 0:
                issues[year] = "non_positive"
            grouped[year].append((start, period, bill, exact))
        previous_end = period.end
    for year in (today.year, today.year - 1):
        if any(i.may_price(year) for i in bills.ignored):
            issues[year] = "ignored_invoice"

    results = {}
    calendar = _calendar_totals(today, periods, bills, results, matches)
    comparable = []
    global_estimate = False
    for year, suffix in ((today.year, "year"), (today.year - 1, "previous_year")):
        key = f"billed_price_{suffix}"
        rows = grouped[year]
        if issues.get(year) == "unmatched" and year in calendar:
            global_estimate = True
            with localcontext() as ctx:
                ctx.prec = 50
                results[key] = round(calendar[year], 4)
            results[f"{key}_attributes"] = {
                "reliability": "global_estimate", "reason": "unmatched",
                "periods": sum(p.end.year == year for p in periods),
                "invoices": sum(b.issued.year == year for b in bills),
            }
            continue
        if year in issues or not rows:
            results[f"{key}_attributes"] = {
                "reliability": "unavailable", "reason": issues.get(year, "no_data"),
            }
            continue
        amount = sum(bill.amount for _, _, bill, _ in rows)
        volume = sum(period.volume for _, period, _, _ in rows)
        average = amount / volume
        estimated = sum(not exact for _, _, _, exact in rows)
        results[key] = round(average, 4)
        results[f"{key}_attributes"] = {
            "reliability": "estimated" if estimated else "confirmed",
            "periods": len(rows), "estimated_periods": estimated,
        }
        coverage = [(start, period.end) for start, period, _, _ in rows]
        comparable.append((coverage, average, estimated))

    if "billed_price_year" not in results or "billed_price_previous_year" not in results:
        results["billed_price_change_attributes"] = {
            "reliability": "unavailable", "reason": "missing_average",
        }
        return results
    if global_estimate:
        # Calendar ratios do not establish that the same cycles were billed.
        results["billed_price_change_attributes"] = {
            "reliability": "unavailable",
            "reason": "different_periods" if len(calendar) == 2 else "missing_totals",
        }
        return results
    current, previous = comparable
    quality = _comparison_quality(current[0], previous[0])
    if quality == "unavailable":
        results["billed_price_change_attributes"] = {
            "reliability": quality, "reason": "different_periods",
        }
        return results
    current_price, previous_price = current[1], previous[1]
    if current[2] or previous[2]:
        quality = "estimated"
    results["billed_price_change_attributes"] = {"reliability": quality}
    with localcontext() as ctx:
        ctx.prec = 50
        change = (current_price / previous_price - 1) * 100
        results["billed_price_change"] = round(change, 2)
    return results


def _variable_price(period, bill, fee, history):
    """Subtract configured daily fees, not payments. Bound work on malformed dates."""
    days = (period.end - period.start).days
    if not 0 < days <= 732:
        return None
    fixed = Decimal(0)
    for offset in range(days):
        day = period.start + timedelta(days=offset)
        _, annual = tariff_on(day, None, fee, history)
        if annual is None:
            return None
        fixed += _daily_fee(day, annual)
        if fixed >= bill.amount:
            return None
    net = bill.amount - fixed.quantize(CENT, rounding=ROUND_HALF_UP)
    return round(net / period.volume, 4) if net > 0 else None


def _forecast_source(today, result, price, fee, history, automatic):
    if price is None:
        return "no_base"
    if not automatic:
        return "manual"
    if result["price_match"] not in ("confirmed", "estimated"):
        return "no_match"
    if not result.get("estimated_variable_price"):
        return "missing_fee" if fee is None else "invalid_rate"
    if (today - result["billed_end"]).days > 366:
        return "stale"
    tomorrow = (today + timedelta(days=1)).isoformat()
    if any(result["billed_start"].isoformat() < stamp <= tomorrow for stamp in history or ()):
        return "dated"
    return "confirmed_bill" if result["price_match"] == "confirmed" else "estimated_bill"


def _compare(period, bill, daily, price, fee, history):
    """Only an exact match may be used for a financial comparison."""
    start, end = period.start, period.end
    if not start:
        return {}
    result = {}
    if bill and period.volume:
        result["invoice_price"] = round(bill.amount / period.volume, 4)
    # Index at day J opens J. Only compare a complete [start, end) window.
    days = (end - start).days
    if days > len(daily):
        return result
    litres = Decimal(0)
    cost = Decimal(0)
    for offset in range(days):
        day = start + timedelta(days=offset)
        if day not in daily:
            return result
        volume = Decimal(str(daily[day]))
        litres += volume
        if bill and price is not None:
            rate, annual = tariff_on(day, price, fee, history)
            cost += volume * Decimal(str(rate)) / 1000 + _daily_fee(day, annual)
    result["billed_volume_delta"] = litres / 1000 - period.volume
    if bill and price is not None:
        result["invoice_delta"] = bill.amount - cost.quantize(CENT, rounding=ROUND_HALF_UP)
    return result


@dataclass(slots=True, repr=False)
class Finances:
    """None means unavailable; an empty tuple means the portal returned no rows."""

    invoices: Invoices | None = None
    periods: tuple[Period, ...] | None = None
    plan: tuple[Instalment, ...] | None = None

    def summary(self, today, daily, price=None, fee=None, history=None, *, automatic=False):
        result = _schedule(self.plan, today) if self.plan is not None else {}
        match, bill = _latest_match(self.periods, self.invoices, today)
        result["price_match"] = match
        if self.invoices:
            latest = self.invoices[-1]
            ignored = [i.issued for i in self.invoices.ignored]
            if all(day and day <= latest.issued for day in ignored):
                result["invoice_date"] = latest.issued
                same_day = [b.issued for b in self.invoices[:-1]] + ignored
                if latest.issued not in same_day:
                    result["invoice_amount"] = latest.amount
        if self.periods:
            last = self.periods[-1]
            result.update(billed_start=last.start, billed_end=last.end,
                          billed_volume=last.volume, billed_index=last.index)
            result.update(_compare(
                last, bill if match == "confirmed" else None, daily, price, fee or 0, history
            ))
            if bill:
                if match == "estimated":
                    result["estimated_invoice_price"] = round(bill.amount / last.volume, 4)
                variable = _variable_price(last, bill, fee, history)
                if variable is not None:
                    result["estimated_variable_price"] = variable
        result.update(_annual_prices(today, self.periods, self.invoices))
        result["forecast_price_source"] = _forecast_source(
            today, result, price, fee, history, automatic
        )
        return result
