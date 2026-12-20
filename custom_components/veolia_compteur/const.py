"""Constants for the national Veolia Eau customer portal."""

from datetime import timedelta

DOMAIN = "veolia_compteur"
NAME = "Veolia Compteur"
PORTAL = "eau.veolia.fr"
CONF_PRICE_PER_M3 = "price_per_m3"
CONF_ANNUAL_FEE = "annual_fee"
CONF_TARIFFS = "tariff_history"
CONF_INTERVAL_HOURS = "interval_hours"
CONF_DELAY_LIMIT = "delay_limit"
INTERVAL_HOURS = ("1", "3", "6", "12", "24")
DEFAULT_INTERVAL_HOURS = "6"
DEFAULT_DELAY_LIMIT = 4
CORRECTION_WINDOW = timedelta(days=35)
HISTORY_MONTHS = 12
