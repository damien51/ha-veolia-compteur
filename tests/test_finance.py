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

    def test_ambiguous_duplicates_are_rejected_in_either_order(self):
        anonymous = bill("2025-03-01", 30)
        identified = dict(anonymous, cle_document="demo-a")
        for rows in ([anonymous, identified], [identified, anonymous], [anonymous, anonymous]):
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                finance.invoices(rows)

    def test_distinct_references_can_share_invoice_details(self):
        first = bill("2025-03-01", 30, cle_document="demo-a")
        second = dict(first, cle_document="demo-b")
        bills = finance.invoices([first, second, first])
        summary = finance.Finances(invoices=bills).summary(date(2025, 3, 5), {})
        self.assertEqual(summary["invoiced_year"], 60)
        self.assertNotIn("invoice_amount", summary)
        with self.assertRaises(ValueError):
            finance.invoices([first, dict(first, montant_facture_ttc=31)])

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
