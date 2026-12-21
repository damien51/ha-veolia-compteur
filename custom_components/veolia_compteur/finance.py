"""Allowlisted financial data for one Veolia subscription. No document references."""

from collections import Counter
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal, ROUND_HALF_UP
import re

from .models import _daily_fee, tariff_on

CENT = Decimal("0.01")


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


def invoices(data) -> tuple[Invoice, ...]:
    """Keep actual water invoices only. Discard temporary deduplication keys."""
    seen = {}
    identified: dict[Invoice, bool] = {}
    result = []
    for row in _rows(data):
        if row.get("code_document") != "CFAEAU":
            continue
        item = Invoice(
            _day(row.get("date_emission")),
            _number(row.get("montant_facture_ttc"), money=True, signed=True),
            _day(row["date_facturation_precedente"]) if row.get("date_facturation_precedente") else None,
            _day(row["date_facturation"]) if row.get("date_facturation") else None,
        )
        key = row.get("cle_document")
        has_key = isinstance(key, str) and bool(key.strip())
        # Equal details are distinguishable only if both documents have a key.
        if item in identified and not (identified[item] and has_key):
            raise ValueError
        identified[item] = has_key
        if has_key:
            if key in seen:
                if seen[key] != item:
                    raise ValueError
                continue
            seen[key] = item
        result.append(item)
    return tuple(sorted(result, key=lambda item: item.issued))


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
    paid = [item for item in active if item.status == "paid"]
    future = [item for item in active if item.status != "paid" and item.day >= today]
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


def _compare(period, bills, daily, price, fee, history):
    """Match both boundaries; an issue date is never proof of a billing period."""
    start, end = period.start, period.end
    if not start:
        return {}
    matches = [bill for bill in bills or () if (bill.start, bill.end) == (start, end)]
    bill = matches[0] if len(matches) == 1 else None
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

    invoices: tuple[Invoice, ...] | None = None
    periods: tuple[Period, ...] | None = None
    plan: tuple[Instalment, ...] | None = None

    def summary(self, today, daily, price=None, fee=0, history=None):
        result = _schedule(self.plan, today) if self.plan is not None else {}
        if self.invoices:
            latest = self.invoices[-1]
            result["invoice_date"] = latest.issued
            if len(self.invoices) == 1 or self.invoices[-2].issued != latest.issued:
                result["invoice_amount"] = latest.amount
        if self.periods:
            last = self.periods[-1]
            result.update(billed_start=last.start, billed_end=last.end,
                          billed_volume=last.volume, billed_index=last.index)
            result.update(_compare(last, self.invoices, daily, price, fee, history))
        for year, suffix in ((today.year, "year"), (today.year - 1, "previous_year")):
            amounts = [i.amount for i in self.invoices or () if i.issued.year == year]
            volumes = [p.volume for p in self.periods or () if p.end.year == year]
            if amounts:
                result[f"invoiced_{suffix}"] = sum(amounts)
            if volumes:
                result[f"billed_{suffix}"] = sum(volumes)
        return result
