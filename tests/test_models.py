"""Synthetic daily readings; no Home Assistant runtime needed."""

from datetime import date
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
