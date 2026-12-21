"""Synthetic daily readings; no Home Assistant runtime needed."""

from datetime import date, timedelta
import importlib.util
from pathlib import Path
import sys
import unittest

path = Path(__file__).resolve().parents[1] / "custom_components/veolia_compteur/models.py"
spec = importlib.util.spec_from_file_location("veolia_models", path)
models = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = models
spec.loader.exec_module(models)


def row(day, litres, index):
    return {"date_releve": day, "consommation": {"litre": litres}, "index": {"m3": index}}


class AdvancedTests(unittest.TestCase):
    def test_reading_debug_output_omits_personal_data(self):
        day = date(2026, 1, 1)
        data, _ = models.parse_readings(
            [row(day.isoformat(), 54321, 98765)], [], day, day, contract_start=day,
        )
        for item in (data, data.weekly, data.average_7d, data.weekly_change):
            self.assertIsNotNone(item)
            self.assertNotRegex(repr(item), r"2026|54321|98765|54\.321")

    def test_completed_months_and_calendar_days(self):
        readings = [row("2025-03-01", 0, 10), row("2025-03-02", 200, 10),
                    row("2025-03-03", 300, 10.2)]
        monthly = [{"annee": year, "mois": i, "consommation": {"m3": value}}
                   for year, values in [(2024, [1] * 12), (2025, [3, 1, 0.5])]
                   for i, value in enumerate(values, 1)]
        data, _ = models.parse_readings(readings, monthly, date(2025, 1, 1),
                                        date(2025, 3, 5), contract_start=date(2023, 1, 1))
        a = data.advanced
        self.assertEqual(a["min_day"], (0, {"date_releve": "2025-03-01"}))
        self.assertEqual(a["max_day"][0], 300)
        self.assertEqual(a["min_month"], (1, {"mois": "2025-02"}))
        self.assertEqual(a["average_month"][0], 2)
        self.assertEqual(a["average_weekend"][0], 100)
        self.assertEqual(a["average_weekday"][0], 300)
        self.assertEqual(a["average_90d"][0], 166.67)
        self.assertEqual(a["day_change"][0], 50)
        self.assertEqual(a["year_change"][0], 100)
        self.assertEqual(a["previous_year"][0], 12)
        self.assertEqual(data.estimated_cost("previous_month", 2, 365), 30)
        self.assertIsNone(data.estimated_cost("previous_week", 2, 365))

    def test_january_and_zero_reference(self):
        first = date(2025, 1, 1)
        days = {first: 0, first + timedelta(days=1): 100}
        a = models.advanced_statistics(days, max(days), max(days), date(2024, 12, 1),
                                       {1: 0.1}, {12: 4})
        self.assertEqual(a["previous_month"][0], 4)
        self.assertNotIn("previous_year", a)
        self.assertNotIn("day_change", a)
        self.assertNotIn("max_month", a)
        self.assertIsNone(a["year_change"][0])

    def test_incomplete_first_month_and_missing_day(self):
        first = date(2025, 1, 20)
        latest = date(2025, 3, 10)
        a = models.advanced_statistics({latest: 0}, latest, latest, first,
                                       {1: 0, 2: 3, 3: 1}, {})
        self.assertNotIn("previous_day", a)
        self.assertEqual(a["min_month"][0], 3)
        self.assertEqual(a["average_year"][0], 80)


class SubscriptionTests(unittest.TestCase):
    def test_multiple_contacts_and_incomplete_contracts(self):
        def contact(key, number):
            return {"id_contact": key, "tiers": [{"id": key, "abonnements": [
                {"id_abonnement": number, "numero_compteur": "meter-" + key},
                {"id_abonnement": 77},
            ]}]}
        a, b = contact("a", 1), contact("b", 2)
        expected = {"1": ("a", "a", "meter-a"), "2": ("b", "b", "meter-b")}
        self.assertEqual(models.subscriptions({"contacts": [a, b]}), expected)
        self.assertEqual(models.subscriptions({"contacts": [b, a, b]}), expected)
        self.assertEqual(models.subscriptions({"contacts": [a, contact("c", 1)]}), {})


class AlertTests(unittest.TestCase):
    def setUp(self):
        self.end = date(2025, 2, 10)
        self.volumes = {self.end - timedelta(days=i): 100 for i in range(33)}

    def alerts(self, **options):
        return {key: pair[0] for key, pair in
                models.usage_alerts(self.volumes, self.end, options).items()}

    def test_strict_threshold_and_isolated_spike(self):
        self.volumes[self.end] = 150
        self.assertFalse(self.alerts()["high_usage"])
        self.assertTrue(self.alerts(high_percent=49)["high_usage"])
        self.assertFalse(self.alerts()["suspected_leak"])

    def test_sustained_excess_excludes_suspect_days(self):
        for i in range(3):
            self.volumes[self.end - timedelta(days=i)] = 131
        self.assertTrue(self.alerts()["suspected_leak"])
        del self.volumes[self.end - timedelta(days=1)]
        self.assertIsNone(self.alerts()["suspected_leak"])

    def test_vacation_dates_stay_private_before_during_and_after(self):
        options = {"away_start": "2025-02-08", "away_end": "2025-02-09"}
        for day, expected, count in [(None, None, None), (7, None, None), (8, True, 1), (10, True, 2)]:
            latest = date(2025, 2, day) if day else None
            state, attrs = models.usage_alerts(self.volumes, latest, options)["away_usage"]
            self.assertIs(state, expected)
            public = {"seuil_l": 20}
            if count is not None:
                public["jours_depassement"] = count
            self.assertEqual(attrs, public)

    def test_delayed_vacation_and_incomplete_history(self):
        self.volumes = {self.end - timedelta(days=1): 25, self.end: 0}
        self.assertIsNone(self.alerts()["high_usage"])
        self.assertTrue(self.alerts(away_start="2025-02-08", away_end="2025-02-09")["away_usage"])
        self.assertIsNone(self.alerts(away_start="2025-02-11", away_end="2025-02-12")["away_usage"])
        self.assertFalse(self.alerts()["away_usage"])


class TariffTests(unittest.TestCase):
    history = {
        "2025-01-08": {"price_per_m3": 4, "annual_fee": 730},
        "2025-01-10": {"price_per_m3": 0, "annual_fee": 0},
    }

    def readings(self, total=8000):
        start = date(2025, 1, 1)
        return models.parse_readings(
            [row(f"2025-01-{i:02}", 1000, i) for i in range(1, 9)],
            [{"annee": 2025, "mois": 1, "consommation": {"litre": total}}],
            start, date(2025, 1, 11), contract_start=start,
        )

    def test_calendar_boundaries(self):
        data, _ = self.readings()
        for period, expected in (("daily", 6), ("weekly", 12), ("monthly", 27), ("yearly", 27)):
            self.assertEqual(data.estimated_cost(period, 2, 365, self.history), expected)
        self.assertEqual(data.forecasts(2, 365, self.history)["forecast_month_cost"], 33)
        self.assertEqual(models.tariff_on(date(2025, 1, 10), 2, 365, self.history), (0, 0))

    def test_conflict_and_fee_only(self):
        data, _ = self.readings(9000)
        self.assertIsNone(data.estimated_cost("monthly", 2, 365, self.history))
        self.assertNotIn("forecast_month_cost", data.forecasts(2, 365, self.history))
        self.assertEqual(data.estimated_cost("monthly", 4, 365, self.history), 45)

    def test_reprice_and_delete(self):
        _, volumes = self.readings()
        start = date(2025, 1, 1)
        original = models.cost_updates({}, volumes, start, 2, 365)
        previous = {d: (v, s) for d, v, s in original}
        changes = models.cost_updates(previous, volumes, start, 2, 365, self.history)
        self.assertEqual(changes, [(date(2025, 1, 8), 6, 27)])
        previous[changes[0][0]] = (6, 27)
        self.assertEqual(models.cost_updates(previous, volumes, start, 2, 365, {}), original[-1:])

    def test_year_boundary_with_gap(self):
        first = date(2024, 12, 31)
        last = date(2025, 1, 2)
        history = {"2025-01-01": {"price_per_m3": 3, "annual_fee": 730}}
        changes = models.cost_updates({}, {first: 1000, last: 1000}, first, 1, 366, history)
        self.assertEqual(changes, [(first, 2, 2), (date(2025, 1, 1), 2, 4), (last, 5, 9)])


class ForecastTests(unittest.TestCase):
    def forecast(self, end=date(2024, 2, 15), today=None, start=date(2024, 1, 1),
                 days=30, totals=(5, 3), price=2):
        readings = [row((end - timedelta(days=i)).isoformat(), 100, 20)
                    for i in range(days)]
        monthly = [{"annee": end.year, "mois": end.month - i, "consommation": {"m3": v}}
                   for i, v in enumerate(reversed(totals))]
        data, _ = models.parse_readings(readings, monthly, start, today or end,
                                        contract_start=start)
        return data.forecasts(price, 366)

    def test_leap_year_delayed_publication_and_official_baseline(self):
        self.assertEqual(self.forecast(today=date(2024, 2, 19)), {
            "forecast_daily_average": 200,
            "forecast_month": 5.8, "forecast_month_remaining": 2.8,
            "forecast_month_cost": 40.6,
            "forecast_year": 40, "forecast_year_remaining": 32,
            "forecast_year_cost": 446, "forecast_average_cost": 37.17,
        })

    def test_partial_contract(self):
        result = self.forecast(start=date(2024, 2, 11), totals=(1,))
        self.assertEqual(result["forecast_month_cost"], 26.6)
        self.assertNotIn("forecast_year", result)

    def test_missing_month_or_day(self):
        for result in (self.forecast(days=29), self.forecast(totals=(3,))):
            self.assertNotIn("forecast_year", result)
            self.assertEqual(result["forecast_month"], 5.8)
        self.assertEqual(self.forecast(today=date(2024, 3, 1)), {})

    def test_no_tariff_and_zero(self):
        result = self.forecast(price=None, totals=(5, 0))
        self.assertEqual(result["forecast_month"], 0)
        self.assertFalse(any(key.endswith("_cost") for key in result))

    def test_closed_year(self):
        result = self.forecast(end=date(2024, 12, 31), start=date(2024, 12, 21),
                               days=11, totals=(2,))
        self.assertEqual(result["forecast_year_remaining"], 0)
        self.assertEqual(result["forecast_average_cost"], 15)


class AuditTests(unittest.TestCase):
    day = date(2025, 1, 2)

    def audit(self, total=600, recorded=None, index=10.4, extra=()):
        return models.parse_readings(
            [row("2025-01-01", 100, 10),
             dict(row("2025-01-03", 200, index), fiabilite_index="X"), *extra],
            [{"annee": 2025, "mois": 1, "consommation": {"litre": total}}],
            date(2025, 1, 1), date(2025, 1, 5),
            contract_start=date(2025, 1, 1), recorded=recorded,
        )

    def test_confirmed_gap_and_replay(self):
        data, volumes = self.audit()
        self.assertEqual(volumes[self.day], 300)
        self.assertEqual(data.weekly.cubic_metres, 0.6)
        self.assertEqual(data.audit["index_quality"], "X")
        self.assertEqual(data.audit["api_gaps"], 1)
        self.assertEqual(data.audit["history_gaps"], 0)
        self.assertFalse(data.audit["consistency_problem"])
        previous = {d: (v, s) for d, v, s in models.statistics_updates({}, volumes)}
        replay, fresh = self.audit(recorded=previous)
        self.assertEqual(replay.audit, data.audit)
        self.assertEqual(models.statistics_updates(previous, fresh), [])

    def test_disagreement(self):
        data, volumes = self.audit(total=500)
        self.assertNotIn(self.day, volumes)
        self.assertEqual(data.audit["year_delta"], -200)
        self.assertEqual(data.audit["year_percent"], -40)
        self.assertTrue(data.audit["consistency_problem"])
        self.assertEqual(data.audit["history_gaps"], 1)

    def test_retained_then_corrected(self):
        previous = {self.day: (350, 450)}
        data, volumes = self.audit(recorded=previous)
        self.assertNotIn(self.day, volumes)
        self.assertEqual(data.audit["month_delta"], 50)
        fixed, _ = self.audit(recorded=previous, extra=[row("2025-01-02", 300, 10.1)])
        self.assertEqual(fixed.audit["api_gaps"], 0)
        self.assertEqual(fixed.audit["month_delta"], 0)

    def test_zero_and_reset(self):
        data, volumes = self.audit(total=300, index=10.1)
        self.assertEqual(volumes[self.day], 0)
        data, volumes = self.audit(total=0, index=1)
        self.assertNotIn(self.day, volumes)
        self.assertIsNone(data.audit["year_percent"])

    def test_duplicate_conflict(self):
        data, volumes = self.audit(extra=[row("2025-01-03", 200, 10.5)])
        self.assertNotIn(self.day, volumes)
        self.assertTrue(data.audit["consistency_problem"])


class CalendarTotalTests(unittest.TestCase):
    def test_missing_february_blocks_annual_cost_and_recovers_on_publication(self):
        start, today = date(2026, 1, 1), date(2026, 3, 4)
        readings = [row((start + timedelta(days=i)).isoformat(), 100, i / 10) for i in range(63)]
        totals = [{"annee": 2026, "mois": i, "consommation": {"m3": value}}
                  for i, value in [(1, 3.1), (3, 0.4)]]
        data, _ = models.parse_readings(readings, totals, start, today, contract_start=start)
        self.assertEqual(sum(data.daily_volumes.values()), 6300)
        self.assertEqual(data.missing_months, (2,))
        self.assertIsNone(data.yearly)
        self.assertTrue(data.audit["consistency_problem"])
        self.assertEqual(data.monthly, 0.4)
        self.assertIsNone(data.estimated_cost("yearly", 4, 0))
        self.assertIsNone(data.estimated_cost("yearly", 4, 0, TariffTests.history))
        self.assertNotIn("forecast_year", data.forecasts(4, 0))
        totals.append({"annee": 2026, "mois": 2, "consommation": {"m3": 2.8}})
        data, _ = models.parse_readings(readings, totals, start, today, contract_start=start)
        self.assertEqual(data.missing_months, ())
        self.assertFalse(data.audit["consistency_problem"])
        self.assertEqual(data.yearly, 6.3)
        self.assertEqual(data.estimated_cost("yearly", 4, 0), 25.2)
        self.assertIn("forecast_year", data.forecasts(4, 0))

    def test_zero_and_precontract_totals(self):
        start = date(2026, 2, 28)
        totals = [{"annee": 2026, "mois": i, "consommation": {"m3": v}}
                  for i, v in [(1, 7), (2, 0)]]
        data, _ = models.parse_readings([row(start, 0, 10)], totals, start, start, contract_start=start)
        self.assertEqual(data.yearly, 0)
        self.assertEqual(data.estimated_cost("yearly", 4, 365), 1)
        self.assertEqual(data.missing_months, ())

    def test_new_month_without_first_reading_is_pending_not_an_anomaly(self):
        start = date(2026, 1, 31)
        totals = [{"annee": 2026, "mois": 1, "consommation": {"m3": 1}}]
        data, _ = models.parse_readings([row(start, 1000, 10)], totals, start,
                                        date(2026, 2, 1), contract_start=start)
        self.assertEqual(data.missing_months, (2,))
        self.assertIsNone(data.audit["consistency_problem"])
        self.assertIsNone(data.monthly_change)
        self.assertIsNone(data.yearly)
        self.assertEqual(data.daily, 1000)


class ReadingTests(unittest.TestCase):
    def setUp(self):
        self.start = date(2024, 12, 1)
        self.end = date(2025, 1, 1)
        self.data, self.v = models.parse_readings(
            [row("2024-12-29", 500, 10), row("2024-12-30", 250, 10.5),
             row("2024-12-31", 750, 10.75), row("2025-01-01", 1000, 11.5)],
            [{"annee": 2025, "mois": 1, "consommation": {"m3": 1}}],
            self.start, self.end, contract_start=self.start,
        )

    def test_index_delta_belongs_to_start_day(self):
        self.assertEqual(self.v[date(2024, 12, 31)], (self.data.index - 10.75) * 1000)
        self.assertEqual(self.data.reading_date, self.data.index_date)
        self.assertEqual(self.data.daily, 1000)

    def test_month(self):
        self.assertEqual(self.v[self.end] / 1000, self.data.monthly)
        self.assertEqual(self.data.yearly, 1)

    def test_week(self):
        self.assertEqual(self.data.weekly.start, date(2024, 12, 30))
        self.assertEqual(self.data.weekly.cubic_metres, 2)

    def test_fee(self):
        self.assertEqual(self.data.estimated_cost("daily", 2, 3650), 12)
        self.assertEqual(models.cost_updates({}, self.v, self.end, 2, 3650),
                         [(self.end, 12, 12)])

    def test_restore_gap_and_correction(self):
        old = {date(2024, 12, 31): (0, 0), self.end: (50, 50)}
        restored = models.restore_dates(old)
        merged = {d: x[0] for d, x in restored.items()}
        merged[date(2025, 1, 2)] = 100
        self.assertEqual(models.statistics_updates({}, merged),
                         [(self.end, 0, 0), (date(2025, 1, 2), 100, 100)])

    def test_retained_newer_day_keeps_latest_reading_and_forecasts_aligned(self):
        start = date(2025, 1, 1)
        latest = date(2025, 2, 10)
        recorded = {start + timedelta(days=i): (100, (i + 1) * 100) for i in range((latest - start).days + 1)}
        recorded[latest] = (250, recorded[latest][1])
        readings = [row((start + timedelta(days=i)).isoformat(), 100, 10 + i * 0.1)
                    for i in range((latest - start).days)]
        monthly = [{"annee": 2025, "mois": 1, "consommation": {"m3": 3.1}},
                   {"annee": 2025, "mois": 2, "consommation": {"m3": 1.15}}]
        data, _ = models.parse_readings(readings, monthly, start, latest,
                                        contract_start=start, recorded=recorded)
        self.assertEqual(data.reading_date, latest)
        self.assertEqual(data.daily, 250)
        self.assertEqual(data.average_30d.end, latest)
        self.assertIn("forecast_year", data.forecasts(2, 365))

    def test_recovered_latest_day_updates_reading_date_and_daily(self):
        recovered_day = date(2025, 1, 3)
        recorded = {recovered_day: (300, 600)}
        data, volumes = models.parse_readings(
            [row("2025-01-01", 100, 10.0), row("2025-01-02", 200, 10.1),
             {"date_releve": "2025-01-04", "index": {"m3": 10.6}}],
            [{"annee": 2025, "mois": 1, "consommation": {"litre": 600}}],
            date(2025, 1, 1), date(2025, 1, 5), contract_start=date(2025, 1, 1),
            recorded=recorded,
        )
        self.assertEqual(volumes[recovered_day], 300)
        self.assertEqual(data.reading_date, recovered_day)
        self.assertEqual(data.daily, 300)

    def test_empty_daily_response_keeps_reading_date_none(self):
        data, volumes = models.parse_readings(
            [], [{"annee": 2025, "mois": 1, "consommation": {"litre": 100}}],
            date(2025, 1, 1), date(2025, 1, 5), contract_start=date(2025, 1, 1),
            recorded={date(2025, 1, 1): (100, 100)},
        )
        self.assertEqual(volumes, {})
        self.assertIsNone(data.reading_date)
        self.assertIsNone(data.daily)
