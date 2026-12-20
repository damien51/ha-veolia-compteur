"""Unit tests for the pure reading and cost helpers."""

from datetime import date
import importlib.util
from pathlib import Path
import sys
import unittest

MODELS_PATH = (
    Path(__file__).resolve().parents[1]
    / "custom_components"
    / "veolia_compteur"
    / "models.py"
)
SPEC = importlib.util.spec_from_file_location("veolia_compteur_models", MODELS_PATH)
models = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = models
SPEC.loader.exec_module(models)


def daily_row(day: str, litres: float, index: float | None = None) -> dict:
    """Build one daily API row."""
    row: dict = {"date_releve": day, "consommation": {"litre": litres}}
    if index is not None:
        row["index"] = {"m3": index}
    return row


def monthly_row(month: dict) -> dict:
    """Build one monthly API row."""
    return month


class ParseReadingsTest(unittest.TestCase):
    """Check the one-day offset between reading date and consumption date."""

    def test_volume_is_stored_on_the_previous_day(self) -> None:
        """A reading dated D carries the volume consumed on D-1."""
        data, volumes = models.parse_readings(
            [daily_row("2026-12-17", 277, 460.72)],
            [],
            date(2026, 12, 1),
            date(2026, 12, 20),
            contract_start=date(2026, 1, 1),
        )
        self.assertEqual(volumes, {date(2026, 12, 16): 277.0})
        self.assertEqual(data.reading_date, date(2026, 12, 17))
        self.assertEqual(data.daily, 277.0)
        self.assertEqual(data.index_date, date(2026, 12, 17))
        self.assertEqual(data.index, 460.72)

    def test_month_start_reading_belongs_to_previous_month(self) -> None:
        """The Dec 1 row is excluded from the December consumption window."""
        data, volumes = models.parse_readings(
            [
                daily_row("2026-12-01", 198),
                daily_row("2026-12-02", 309),
                daily_row("2026-12-03", 173),
            ],
            [monthly_row({"annee": 2026, "mois": 12, "consommation": {"m3": 0.482}})],
            date(2026, 12, 1),
            date(2026, 12, 20),
            contract_start=date(2026, 1, 1),
        )
        self.assertEqual(
            volumes,
            {date(2026, 12, 1): 309.0, date(2026, 12, 2): 173.0},
        )
        self.assertEqual(data.monthly, 0.482)
        self.assertEqual(round(sum(volumes.values()) / 1000, 6), data.monthly)

    def test_week_counts_consumption_days(self) -> None:
        """The Monday-to-Sunday week follows consumption days, not reading days."""
        readings = [
            daily_row(f"2026-12-{day:02d}", 100) for day in range(15, 22)
        ]
        data, _ = models.parse_readings(
            readings,
            [],
            date(2026, 12, 1),
            date(2026, 12, 21),
            contract_start=date(2026, 1, 1),
            recorded={date(2026, 12, 10): (100, 1000)},
        )
        self.assertEqual(data.weekly.start, date(2026, 12, 14))
        self.assertEqual(data.weekly.last_reading, date(2026, 12, 20))
        self.assertEqual(data.weekly.days, 7)
        self.assertEqual(data.weekly.cubic_metres, 0.7)

    def test_daily_cost_uses_consumption_day_for_the_fee(self) -> None:
        """A Jan 1 reading is priced with Dec 31 of the previous leap year."""
        data, _ = models.parse_readings(
            [daily_row("2029-01-01", 1000)],
            [],
            date(2028, 12, 1),
            date(2029, 1, 2),
            contract_start=date(2028, 1, 1),
        )
        self.assertEqual(data.estimated_cost("daily", 1.0, 366.0), 2.0)

    def test_cost_updates_follow_consumption_day(self) -> None:
        """Daily cost statistics are written on the day of consumption."""
        day = date(2026, 12, 16)
        updates = models.cost_updates(
            {}, {day: 277.0}, day, 3.6439, 106.28
        )
        expected = 277 * 3.6439 / 1000 + 106.28 / 365
        self.assertEqual(len(updates), 1)
        self.assertEqual(updates[0][0], day)
        self.assertAlmostEqual(updates[0][1], expected, places=6)
        self.assertAlmostEqual(updates[0][2], expected, places=6)


if __name__ == "__main__":
    unittest.main()
