"""Synthetic documents and instalments, without Home Assistant or network traffic."""

from datetime import date
from decimal import Decimal
from importlib import import_module
from pathlib import Path
import sys
from types import ModuleType
import unittest
from unittest.mock import patch

package = ModuleType("veolia_finance_test")
package.__path__ = [str(Path(__file__).resolve().parents[1] / "custom_components/veolia_compteur")]
with patch.dict(sys.modules, {package.__name__: package}):
    finance = import_module(f"{package.__name__}.finance")


def payment(day, amount, status="not-reported"):
    return {"date": day, "montant": amount, "etat_prelevement": status, "extra": "private"}


def bill(day, amount, **kwargs):
    return {"date_emission": day, "montant_facture_ttc": amount, "code_document": "CFAEAU",
            "solde_facture_ttc": 999, **kwargs}


class FinanceTests(unittest.TestCase):
    def test_issue_delay_without_dates_is_not_a_confirmed_price(self):
        periods = finance.periods([{
            "date_facturation_precedente": "2025-01-01", "date_facturation": "2025-02-01",
            "volume_facture_eau": {"m3": 10},
        }])
        for day in ("01", "04", "08"):
            invoices = finance.invoices([bill(f"2025-02-{day}", 71)])
            data = finance.Finances(invoices=invoices, periods=periods)
            result = data.summary(date(2025, 2, 10), {}, 2, 365)
            self.assertEqual(result["price_match"], "estimated")
            self.assertEqual(result["estimated_invoice_price"], Decimal("7.10"))
            self.assertEqual(result["estimated_variable_price"], 4)
            self.assertEqual(result["forecast_price_source"], "manual")
            self.assertEqual(result["billed_price_year"], Decimal("7.10"))
            self.assertEqual(result["billed_price_year_attributes"], {
                "reliability": "estimated", "periods": 1, "estimated_periods": 1,
            })
            for key in ("invoice_price", "invoice_delta", "billed_volume_delta"):
                self.assertNotIn(key, result)

    def test_unreliable_matches_do_not_supply_a_rate(self):
        period = {"date_facturation_precedente": "2025-01-01", "date_facturation": "2025-02-01"}
        cases = [
            ("no_invoice", []),
            ("outside_window", [bill("2025-02-09", 50)]),
            ("outside_window", [bill("2025-01-31", 50)]),
            ("conflict", [bill("2025-02-04", 50, date_facturation="2025-01-31")]),
            ("conflict", [bill("2025-02-04", 50, date_facturation_precedente="2025-01-02")]),
            ("credit", [bill("2025-02-04", -1, **period)]),
            ("credit", [bill("2025-02-04", 0)]),
            ("ambiguous", [bill("2025-02-02", 50), bill("2025-02-04", 60)]),
            ("ambiguous", [bill("2025-02-02", 50, **period), bill("2025-02-04", -5)]),
            ("ambiguous", [bill("2025-02-02", -5), bill("2025-02-04", 50, **period)]),
            ("ambiguous", [bill("2025-02-02", 50, **period), bill("2025-02-04", 60, **period)]),
        ]
        periods = finance.periods([{**period, "volume_facture_eau": {"m3": 10}}])
        for reason, rows in cases:
            with self.subTest(reason=reason, rows=rows):
                data = finance.Finances(invoices=finance.invoices(rows), periods=periods)
                result = data.summary(date(2025, 3, 1), {}, 2, 0, automatic=True)
                self.assertEqual(result["price_match"], reason)
                self.assertEqual(result["forecast_price_source"], "no_match")
                if reason in ("outside_window", "conflict"):
                    self.assertEqual(result["billed_price_year"], 5)
                    self.assertEqual(result["billed_price_year_attributes"]["reliability"], "global_estimate")
                else:
                    self.assertNotIn("billed_price_year", result)
                    self.assertEqual(result["billed_price_year_attributes"]["reliability"], "unavailable")
                for key in ("invoice_price", "estimated_invoice_price", "estimated_variable_price"):
                    self.assertNotIn(key, result)

    def test_zero_volume_incomplete_or_competing_period(self):
        data = finance.Finances(invoices=finance.invoices([bill("2025-02-04", 40)]))
        latest = {"date_facturation": "2025-02-01", "volume_facture_eau": {"m3": 10}}
        complete = dict(latest, date_facturation_precedente="2025-01-30")
        for expected, periods in [
            ("no_period", [latest]),
            ("no_volume", [dict(complete, volume_facture_eau={"m3": 0})]),
            ("ambiguous", [dict(latest, date_facturation="2025-01-30"), complete]),
        ]:
            data.periods = finance.periods(periods)
            result = data.summary(date(2025, 2, 6), {}, 1, 0, automatic=True)
            self.assertEqual(result["price_match"], expected)
            self.assertEqual(result["forecast_price_source"], "no_match")

    def test_fixed_fee_boundaries_and_new_year_invoice(self):
        bounds = {"date_facturation_precedente": "2024-12-29", "date_facturation": "2024-12-31"}
        data = finance.Finances(
            periods=finance.periods([{**bounds, "volume_facture_eau": {"m3": 2}}]),
            invoices=finance.invoices([bill("2025-01-03", 11, **bounds)]),
        )
        history = {"2024-12-30": {"annual_fee": 732, "price_per_m3": 3}}
        result = data.summary(date(2025, 1, 5), {}, 1, 366, history, automatic=True)
        self.assertEqual(result["invoice_price"], Decimal("5.5"))
        self.assertEqual(result["price_match"], "confirmed")
        self.assertEqual(result["estimated_variable_price"], 4)
        self.assertEqual(result["forecast_price_source"], "dated")
        self.assertEqual(result["billed_price_previous_year"], Decimal("5.5"))
        self.assertNotIn("billed_price_year", result)
        self.assertNotIn("estimated_invoice_price", result)
        self.assertNotIn("invoice_delta", result)
        for source, today, price, fee in [
            ("no_base", date(2025, 1, 4), None, 0),
            ("missing_fee", date(2025, 1, 4), 2, None),
            ("invalid_rate", date(2025, 1, 4), 2, 3660),
            ("confirmed_bill", date(2025, 1, 4), 2, 0),
            ("stale", date(2026, 1, 4), 2, 0),
        ]:
            result = data.summary(today, {}, price, fee, automatic=True)
            self.assertEqual(result["forecast_price_source"], source)

    def test_annual_average_is_weighted_and_change_requires_matching_coverage(self):
        bills, periods = [], []
        for year in (2024, 2025):
            for month, volume, amount in [(1, 1, 2), (2, 3, 18 if year == 2025 else 14)]:
                bounds = {"date_facturation_precedente": f"{year}-0{month}-01",
                          "date_facturation": f"{year}-0{month + 1}-01"}
                bills.append(bill(f"{year}-0{month + 1}-04", amount, **bounds))
                periods.append({**bounds, "volume_facture_eau": {"m3": volume}})

        def summary(documents, readings):
            return finance.Finances(
                invoices=finance.invoices(documents), periods=finance.periods(readings)
            ).summary(date(2025, 4, 1), {})

        result = summary(bills, periods)
        self.assertEqual(result["billed_price_year"], 5)
        self.assertEqual(result["billed_price_previous_year"], 4)
        self.assertEqual(result["billed_price_change"], 25)
        self.assertEqual(result["billed_price_change_attributes"]["reliability"], "confirmed")
        self.assertEqual(result["billed_price_year_attributes"]["reliability"], "confirmed")
        self.assertNotIn("billed_price_change", summary(bills[:-1], periods[:-1]))
        partial = summary(bills[:-1], periods)
        self.assertEqual(partial["billed_price_year"], Decimal("0.5"))
        self.assertEqual(partial["billed_price_year_attributes"], {
            "reliability": "global_estimate", "reason": "unmatched", "periods": 2, "invoices": 1,
        })
        self.assertNotIn("billed_price_change", partial)
        self.assertEqual(partial["billed_price_change_attributes"]["reason"], "different_periods")
        for rows in (bills + [bill("2025-03-05", -1)], bills + [
                dict(bills[-1], montant_facture_ttc=10)]):
            result = summary(rows, periods)
            self.assertNotIn("billed_price_year", result)
            self.assertNotIn("billed_price_change", result)
            self.assertEqual(result["billed_price_previous_year"], 4)

    def test_half_year_uses_matching_reference_with_annual_totals_unchanged(self):
        periods, invoices = [], []
        for start, end, amount, volume in [
            ("2024-01-01", "2024-07-01", 100, 40),
            ("2024-07-01", "2024-12-31", 150, 50),
            ("2025-01-01", "2025-07-01", 120, 35),
        ]:
            bounds = {"date_facturation_precedente": start, "date_facturation": end}
            periods.append({**bounds, "volume_facture_eau": {"m3": volume}})
            invoices.append(bill(end, amount, **bounds))
        data = finance.Finances(finance.invoices(invoices), finance.periods(periods))
        result = data.summary(date(2025, 7, 5), {})
        self.assertEqual(result["invoiced_previous_year"], 250)
        self.assertEqual(result["billed_previous_year"], 90)
        for key, reference in [("invoiced", 100), ("billed", 40)]:
            self.assertEqual(result[f"{key}_year_attributes"], {
                "reference_year": 2024, "reference_total": reference, "periods": 1, "reliability": "confirmed",
            })
        self.assertNotIn("billed_price_change", result)

    def test_reference_requires_unambiguous_cycles_and_positive_baseline(self):
        today = date(2025, 7, 14)
        for start, end, value, quality in [
            ("2025-01-03", "2025-07-04", 10, "estimated"),
            ("2025-01-01", "2025-07-01", 0, "confirmed"),
            ("2025-01-01", "2025-07-01", -1, "unavailable"),
            ("2025-01-01", "2025-07-13", 10, "unavailable"),
            (None, "2025-07-01", 10, "unavailable"),
        ]:
            invoices = finance.invoices([
                bill("2024-07-01", 10, date_facturation_precedente="2024-01-01", date_facturation="2024-07-01"),
                bill(end, value, date_facturation_precedente=start, date_facturation=end),
            ])
            result = finance.Finances(invoices).summary(today, {})
            self.assertEqual(result["invoiced_year_attributes"]["reliability"], quality)
        for previous in (0, -5):
            data = finance.Finances(finance.invoices([
                bill(f"{year}-07-01", amount, date_facturation_precedente=f"{year}-01-01",
                     date_facturation=f"{year}-07-01") for year, amount in [(2024, previous), (2025, 15)]
            ]))
            self.assertNotIn("reference_total", data.summary(today, {})["invoiced_year_attributes"])

    def test_calendar_fallback_only_for_unmatched_year_and_not_for_forecasts(self):
        periods = finance.periods([
            {"date_facturation_precedente": "2024-01-01", "date_facturation": "2024-11-30",
             "volume_facture_eau": {"m3": 5}},
            {"date_facturation_precedente": "2024-11-30", "date_facturation": "2025-06-01",
             "volume_facture_eau": {"m3": 1}},
            {"date_facturation_precedente": "2025-06-01", "date_facturation": "2025-12-01",
             "volume_facture_eau": {"m3": 3}},
        ])
        first = bill("2024-12-15", 20, cle_document="demo-a")
        invoices = finance.invoices([
            first, first, dict(first, code_document="REMINDER", montant_facture_ttc=1000),
            bill("2025-06-04", 2), bill("2025-12-04", 18),
        ])
        data = finance.Finances(invoices, periods)
        result = data.summary(date(2025, 12, 21), {}, 3, 0, automatic=True)
        self.assertEqual(result["billed_price_previous_year"], 4)
        self.assertEqual(result["billed_price_previous_year_attributes"]["reliability"], "global_estimate")
        self.assertEqual(result["billed_price_year"], 5)
        self.assertEqual(result["billed_price_year_attributes"]["reliability"], "estimated")
        self.assertNotIn("billed_price_change", result)
        self.assertEqual(result["billed_price_change_attributes"]["reason"], "different_periods")
        self.assertEqual(result["estimated_variable_price"], 6)
        self.assertEqual(result["forecast_price_source"], "estimated_bill")

    def test_unmatched_totals_do_not_generate_cross_year_change(self):
        periods = finance.periods([
            {"date_facturation_precedente": "2024-01-01", "date_facturation": "2024-06-01",
             "volume_facture_eau": {"m3": 2}},
            {"date_facturation_precedente": "2024-06-01", "date_facturation": "2024-12-31",
             "volume_facture_eau": {"m3": 3}},
            {"date_facturation_precedente": "2024-12-31", "date_facturation": "2025-06-01",
             "volume_facture_eau": {"m3": 6}},
        ])
        docs = [bill("2024-06-03", 10), bill("2025-01-03", 12), bill("2025-06-20", 18)]
        result = finance.Finances(finance.invoices(docs), periods).summary(date(2025, 7, 1), {})
        self.assertEqual(result["billed_price_previous_year"], Decimal("4.4"))
        self.assertEqual(result["billed_price_year"], 5)
        self.assertEqual(result["invoiced_year"], 30)
        self.assertEqual(result["invoiced_previous_year"], 10)
        self.assertNotIn("billed_price_change", result)
        self.assertEqual(result["billed_price_change_attributes"]["reason"], "different_periods")
        result = finance.Finances(finance.invoices(docs[1:]), periods[1:]).summary(date(2025, 7, 1), {})
        self.assertEqual(result["billed_price_previous_year"], 4)
        self.assertNotIn("billed_price_change", result)
        self.assertEqual(result["billed_price_change_attributes"]["reason"], "missing_totals")

    def test_aggregate_never_overrides_ambiguity_or_nonpositive_data(self):
        periods = finance.periods([{
            "date_facturation_precedente": "2025-01-01", "date_facturation": "2025-02-01",
            "volume_facture_eau": {"m3": 10},
        }])
        for rows in (
            [bill("2025-02-03", 30), bill("2025-02-04", 31), bill("2025-02-22", 5)],
            [bill("2025-02-03", 30), bill("2025-02-22", -2)],
            [bill("2025-02-22", 30), bill("2025-02-23", 0)],
            [bill("2025-03-10", 30)],
            [bill("2025-02-22", 30, date_facturation="2025-04-01")],
        ):
            result = finance.Finances(finance.invoices(rows), periods).summary(date(2025, 3, 1), {})
            self.assertNotIn("billed_price_year", result)
            self.assertEqual(result["billed_price_year_attributes"]["reliability"], "unavailable")

    def test_aggregate_estimates_without_period_starts_have_no_change(self):
        data = finance.Finances(
            finance.invoices([bill("2024-04-30", 1), bill("2025-04-30", 1)]),
            finance.periods([
                {"date_facturation": "2024-04-01", "volume_facture_eau": {"m3": 3}},
                {"date_facturation": "2025-04-01", "volume_facture_eau": {"m3": 6}},
            ]),
        )
        result = data.summary(date(2025, 5, 1), {}, 2, 0, automatic=True)
        self.assertEqual(result["billed_price_year"], Decimal("0.1667"))
        self.assertEqual(result["billed_price_previous_year"], Decimal("0.3333"))
        self.assertNotIn("billed_price_change", result)
        self.assertEqual(result["billed_price_change_attributes"]["reason"], "different_periods")
        self.assertEqual(result["forecast_price_source"], "no_match")
        self.assertNotIn("estimated_variable_price", result)

    def test_january_issue_counts_once_in_december_and_mixed_prices_are_weighted(self):
        periods = finance.periods([
            {"date_facturation_precedente": start, "date_facturation": end,
             "volume_facture_eau": {"m3": volume}}
            for start, end, volume in [
                ("2024-07-01", "2024-12-31", 3), ("2025-01-01", "2025-07-01", 1),
                ("2025-07-01", "2025-12-01", 3),
            ]
        ])
        invoices = finance.invoices([
            bill("2025-01-03", 12),
            bill("2025-07-27", 2, date_facturation_precedente="2025-01-01", date_facturation="2025-07-01"),
            bill("2025-12-04", 18, date_facturation="2025-12-01"),
        ])
        result = finance.Finances(invoices, periods).summary(date(2025, 12, 21), {})
        self.assertEqual(result["billed_price_previous_year"], 4)
        self.assertEqual(result["billed_price_year"], 5)
        self.assertEqual(result["billed_price_year_attributes"], {
            "reliability": "estimated", "periods": 2, "estimated_periods": 1,
        })
        self.assertEqual(result["invoiced_year"], 32)
        self.assertNotIn("billed_price_change", result)
        self.assertEqual(result["billed_price_change_attributes"]["reason"], "different_periods")

    def test_single_invoice_cannot_price_two_periods_across_new_year(self):
        data = finance.Finances(
            periods=finance.periods([
                {"date_facturation_precedente": "2024-09-01", "date_facturation": "2024-12-31",
                 "volume_facture_eau": {"m3": 3}},
                {"date_facturation_precedente": "2024-12-31", "date_facturation": "2025-01-02",
                 "volume_facture_eau": {"m3": 1}},
            ]),
            invoices=finance.invoices([bill("2025-01-03", 12)]),
        )
        result = data.summary(date(2025, 1, 10), {})
        for key in ("billed_price_previous_year", "billed_price_year"):
            self.assertNotIn(key, result)
            self.assertEqual(result[f"{key}_attributes"]["reason"], "ambiguous")
        self.assertEqual(result["billed_price_change_attributes"]["reason"], "missing_average")

    def test_annual_change_distinguishes_shifted_dates_and_estimated_matches(self):
        for start, end, exact, expected in [
            ("2025-01-10", "2025-06-10", False, "estimated"),
            ("2025-01-10", "2025-06-10", True, "confirmed"),
            ("2025-01-17", "2025-06-17", True, "estimated"),
            ("2025-01-18", "2025-06-18", True, "unavailable"),
            ("2025-01-03", "2025-06-17", True, "unavailable"),
        ]:
            with self.subTest(start=start, end=end, exact=exact):
                old = {"date_facturation_precedente": "2024-01-10", "date_facturation": "2024-06-10"}
                new = {"date_facturation_precedente": start, "date_facturation": end}
                data = finance.Finances(
                    periods=finance.periods([{**bounds, "volume_facture_eau": {"m3": 3}}
                                             for bounds in (old, new)]),
                    invoices=finance.invoices([
                        bill("2024-06-13", 12, **old),
                        bill("2025-06-21", 15, **new) if exact else bill("2025-06-13", 15),
                    ]),
                )
                result = data.summary(date(2025, 7, 1), {})
                self.assertEqual(result["billed_price_change_attributes"]["reliability"], expected)
                if expected == "unavailable":
                    self.assertNotIn("billed_price_change", result)
                else:
                    self.assertEqual(result["billed_price_change"], 25)

    def test_leap_day_shift_and_missing_start(self):
        data = finance.Finances(invoices=finance.invoices([
            bill("2024-03-03", 10), bill("2025-03-03", 15),
        ]))
        for start in ("2024-01-01", None):
            data.periods = finance.periods([
                {"date_facturation_precedente": start, "date_facturation": "2024-02-29",
                 "volume_facture_eau": {"m3": 5}},
                {"date_facturation_precedente": "2025-01-01", "date_facturation": "2025-02-28",
                 "volume_facture_eau": {"m3": 5}},
            ])
            result = data.summary(date(2025, 3, 5), {})
            self.assertEqual(result["billed_price_previous_year"], 2)
            self.assertEqual(result["billed_price_year"], 3)
            if start:
                self.assertEqual(result["billed_price_change"], 50)
                self.assertEqual(result["billed_price_change_attributes"]["reliability"], "estimated")
            else:
                self.assertNotIn("billed_price_change", result)

    def test_cross_year_overlap_blocks_price_even_with_an_exact_document(self):
        bounds = {"date_facturation_precedente": "2024-12-01", "date_facturation": "2025-02-01"}
        data = finance.Finances(
            periods=finance.periods([
                {"date_facturation": "2024-12-15", "volume_facture_eau": {"m3": 5}},
                {**bounds, "volume_facture_eau": {"m3": 8}},
            ]),
            invoices=finance.invoices([bill("2025-02-02", 40, **bounds)]),
        )
        result = data.summary(date(2025, 2, 4), {}, 3, 0, automatic=True)
        self.assertEqual(result["price_match"], "ambiguous")
        self.assertNotIn("billed_price_year", result)
        self.assertNotIn("estimated_variable_price", result)

    def test_calendar_is_not_payment_evidence(self):
        rows = [
            payment("2025-03-05", "25,09"), payment("2025-01-05", 25.10, "paid"),
            payment("2025-02-05", 25.10), payment("2025-03-01", 100, "cancelled"),
            payment("2025-04-04", 25.10),
        ]
        data = finance.Finances(plan=finance.plan({"prelevements_echeancier": rows}))
        result = data.summary(date(2025, 3, 5), {})
        self.assertEqual(result["plan_total"], Decimal("100.39"))
        self.assertEqual(result["plan_paid"], Decimal("25.10"))
        self.assertEqual(result["plan_future"], Decimal("50.19"))
        self.assertEqual(result["usual_payment"], Decimal("25.10"))
        self.assertEqual(result["next_payment"], Decimal("25.09"))
        self.assertEqual(result["future_count"], 2)
        self.assertEqual(result["schedule"][1]["status"], "unconfirmed")
        self.assertNotIn("private", str(result))
        self.assertNotIn("not-reported", str(result))
        later = data.summary(date(2025, 3, 6), {})
        self.assertEqual(later["next_payment_date"], date(2025, 4, 4))
        self.assertEqual(later["plan_paid"], result["plan_paid"])

    def test_instalment_marked_paid_early_stays_upcoming_until_its_date(self):
        data = finance.Finances(plan=finance.plan({"prelevements_echeancier": [
            payment("2025-01-05", 25.10, "paid"), payment("2025-02-05", 25.10, "paid"),
            payment("2025-03-05", 25.10),
        ]}))
        for today in (date(2025, 1, 20), date(2025, 2, 4)):
            with self.subTest(today=today):
                result = data.summary(today, {})
                self.assertEqual(result["next_payment_date"], date(2025, 2, 5))
                self.assertEqual(result["last_payment_date"], date(2025, 1, 5))
                self.assertEqual(result["plan_paid"], Decimal("25.10"))
                self.assertEqual(result["plan_future"], Decimal("50.20"))
                self.assertEqual(result["future_count"], 2)
                self.assertEqual([item["status"] for item in result["schedule"]],
                                 ["paid", "upcoming", "upcoming"])
        due = data.summary(date(2025, 2, 5), {})
        self.assertEqual(due["last_payment_date"], date(2025, 2, 5))
        self.assertEqual(due["next_payment_date"], date(2025, 3, 5))
        self.assertEqual(due["plan_paid"], Decimal("50.20"))
        self.assertEqual(due["future_count"], 1)

    def test_absence_outage_and_bad_data_are_distinct(self):
        today = date(2025, 1, 1)
        self.assertNotIn("plan_active", finance.Finances().summary(today, {}))
        empty = finance.Finances(plan=()).summary(today, {})
        self.assertFalse(empty["plan_active"])
        self.assertIsNone(empty["plan_total"])
        for value in (None, True, float("nan"), -1, "1.001", "unexpected"):
            with self.assertRaises(ValueError):
                finance.plan({"prelevements_echeancier": [payment("2025-01-01", value)]})
        with self.assertRaises(ValueError):
            finance.plan({"prelevements_echeancier": [
                payment("2025-01-01", 10), payment("2025-01-01", 11)
            ]})

    def test_duplicate_document_reminder_and_credit(self):
        first = bill("2024-12-01", 30, cle_document="demo-a")
        bills = finance.invoices([
            first, {"code_document": "REMINDER", "montant_facture_ttc": 100},
            bill("2025-02-01", -2), first, bill("2025-01-01", 20),
        ])
        data = finance.Finances(invoices=bills)
        summary = data.summary(date(2025, 3, 1), {})
        self.assertEqual(summary["invoice_amount"], -2)
        self.assertEqual(summary["invoiced_year"], 18)
        self.assertEqual(summary["invoiced_previous_year"], 30)
        self.assertNotIn("demo-a", str(summary))
        self.assertNotIn("plan_paid", summary)
        self.assertEqual(data.summary(date(2026, 1, 1), {})["invoiced_previous_year"], 18)

    def test_ambiguous_duplicates_never_supply_a_total_in_either_order(self):
        anonymous = bill("2025-03-01", 30)
        identified = dict(anonymous, cle_document="demo-a")
        for rows in ([anonymous, identified], [identified, anonymous], [anonymous, anonymous],
                     [identified, anonymous, identified]):
            with self.subTest(rows=rows):
                bills = finance.invoices([bill("2024-03-01", 20), *rows])
                self.assertEqual((len(bills), len(bills.ignored)), (2, 1))
                result = finance.Finances(bills).summary(date(2025, 3, 5), {})
                self.assertNotIn("invoiced_year", result)
                self.assertNotIn("invoice_amount", result)
                self.assertEqual(result["invoice_date"], date(2025, 3, 1))
                self.assertEqual(result["invoiced_previous_year"], 20)
                self.assertEqual(result["invoiced_year_attributes"]["ignored_invoices"], 1)

    def test_contradictory_versions_are_all_ignored_as_one_invoice(self):
        first = bill("2025-03-01", 30, cle_document="demo-a")
        old = bill("2024-03-01", 20)
        for other, previous in ((dict(first, montant_facture_ttc=31), 20),
                                (dict(first, date_emission="2024-12-30"), None)):
            for rows in ([old, first, other], [other, first, old, first]):
                with self.subTest(rows=rows):
                    bills = finance.invoices(rows)
                    self.assertEqual((len(bills), len(bills.ignored)), (1, 1))
                    result = finance.Finances(bills).summary(date(2025, 3, 5), {})
                    self.assertNotIn("invoiced_year", result)
                    self.assertNotIn("invoice_date", result)
                    self.assertEqual(result.get("invoiced_previous_year"), previous)

    def _two_years(self):
        invoices, periods = [], []
        for year, amount in ((2024, 40), (2025, 50)):
            bounds = {"date_facturation_precedente": f"{year}-01-01", "date_facturation": f"{year}-06-01"}
            invoices.append(bill(f"{year}-06-10", amount, **bounds))
            periods.append({**bounds, "volume_facture_eau": {"m3": 10}})
        return invoices, finance.periods(periods)

    def _with(self, *rows):
        invoices, periods = self._two_years()
        data = finance.Finances(finance.invoices([*rows, *invoices]), periods)
        return data.summary(date(2025, 12, 1), {}, 3, 0, automatic=True)

    def test_one_unreadable_invoice_does_not_hide_the_unrelated_ones(self):
        complete = self._with()
        self.assertEqual(complete["billed_price_change"], 25)
        self.assertEqual(complete["forecast_price_source"], "confirmed_bill")
        self.assertNotIn("ignored_invoices", complete["invoiced_year_attributes"])

        # Older than both years: every figure is the same, but the gap is reported.
        result = self._with(bill("2023-06-10", "unexpected"))
        self.assertEqual(result["invoiced_year_attributes"].pop("ignored_invoices"), 1)
        self.assertEqual(result, complete)

    def test_unreadable_invoice_hides_only_results_that_may_depend_on_it(self):
        price = {"reliability": "unavailable", "reason": "ignored_invoice"}
        for day, total, previous_total, average, previous_average, latest in (
            ("2025-09-10", False, True, False, True, False),  # After the latest readable invoice.
            ("2025-06-10", False, True, False, True, None),  # Same day: the date is still known.
            ("2025-02-10", False, True, False, True, True),
            ("2025-01-03", False, True, False, False, True),  # May close a December period.
            ("2024-09-10", True, False, True, False, True),
            ("unreadable", False, False, False, False, False),
            (None, False, False, False, False, False),
        ):
            with self.subTest(day=day):
                result = self._with(bill(day, "unexpected"))
                for key, known in (("invoiced_year", total), ("invoiced_previous_year", previous_total),
                                   ("billed_price_year", average), ("billed_price_previous_year", previous_average),
                                   ("invoice_amount", bool(latest)), ("invoice_date", latest is not False)):
                    self.assertEqual(key in result, known, key)
                    if key.startswith("billed_price"):
                        self.assertEqual(result[f"{key}_attributes"] == price, not known)
                # Both years are needed for a change, whichever of them is incomplete.
                self.assertNotIn("billed_price_change", result)
                self.assertEqual(result["invoiced_year_attributes"], {
                    "reliability": "unavailable", "reason": "ignored_invoice", "ignored_invoices": 1,
                })
                # Volumes come from the periods, not from the invoices.
                self.assertEqual(result["billed_year_attributes"]["reliability"], "confirmed")
                usable = day in ("2025-02-10", "2025-01-03", "2024-09-10")
                self.assertEqual(result["price_match"], "confirmed" if usable else "no_invoice")
                self.assertEqual(result["forecast_price_source"], "confirmed_bill" if usable else "no_match")
                self.assertEqual("invoice_price" in result, usable)
                self.assertNotIn("unexpected", str(result))

    def test_readable_end_of_an_ignored_invoice_locates_its_price(self):
        for end, previous in (("2025-08-01", True), ("2024-08-01", False), ("unreadable", False)):
            with self.subTest(end=end):
                result = self._with(bill("2025-09-10", None, date_facturation=end))
                self.assertNotIn("billed_price_year", result)
                self.assertEqual("billed_price_previous_year" in result, previous)
        # No arithmetic error on the first representable date.
        self.assertEqual(len(finance.invoices([bill("0001-01-01", None)]).ignored), 1)

    def test_only_unreadable_invoices_or_an_unexpected_answer(self):
        bills = finance.invoices([bill("2025-06-10", None), bill("2025-07-10", True)])
        result = finance.Finances(bills, self._two_years()[1]).summary(date(2025, 12, 1), {})
        self.assertEqual(result["price_match"], "no_invoice")
        self.assertEqual(result["invoiced_year_attributes"]["ignored_invoices"], 2)
        self.assertFalse(any(key.startswith("invoice") and not key.endswith("_attributes") for key in result))
        for data in ({}, None, "text", [bill("2025-06-10", 5), "text"], [{}] * 1001):
            with self.assertRaises(ValueError):
                finance.invoices(data)

    def test_distinct_references_can_share_invoice_details(self):
        first = bill("2025-03-01", 30, cle_document="demo-a")
        second = dict(first, cle_document="demo-b")
        bills = finance.invoices([first, second, first])
        summary = finance.Finances(invoices=bills).summary(date(2025, 3, 5), {})
        self.assertEqual(summary["invoiced_year"], 60)
        self.assertNotIn("invoice_amount", summary)

    def test_compare_only_with_matching_bounds_and_complete_days(self):
        today = date(2025, 2, 1)
        bounds = {"date_facturation_precedente": "2025-01-01", "date_facturation": "2025-01-03"}
        periods = finance.periods([{**bounds, "volume_facture_eau": {"litre": 2000},
                                    "index_facture": "40"}])
        daily = {date(2025, 1, 1): 1000, date(2025, 1, 2): 800, date(2025, 1, 3): 700}
        data = finance.Finances(periods=periods, invoices=finance.invoices([bill("2025-01-03", 9)]))
        result = data.summary(today, daily, 2)
        self.assertEqual(result["billed_volume_delta"], Decimal("-0.2"))
        self.assertNotIn("invoice_price", result)
        self.assertNotIn("invoice_delta", result)
        data.invoices = finance.invoices([bill("2025-01-07", 9, **bounds)])
        history = {"2025-01-02": {"price_per_m3": 3, "annual_fee": 365}}
        result = data.summary(today, daily, 2, 365, history)
        self.assertEqual(result["invoice_price"], Decimal("4.50"))
        self.assertEqual(result["invoice_delta"], Decimal("2.60"))
        del daily[date(2025, 1, 2)]
        partial = data.summary(today, daily, 2)
        self.assertNotIn("invoice_delta", partial)
        self.assertNotIn("billed_volume_delta", partial)
