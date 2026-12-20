"""Constants for the national Veolia Eau customer portal."""

from datetime import timedelta

DOMAIN = "veolia_compteur"
NAME = "Veolia Compteur"
PORTAL = "eau.veolia.fr"
CONF_PRICE_PER_M3 = "price_per_m3"
CONF_ANNUAL_FEE = "annual_fee"
UPDATE_INTERVAL = timedelta(hours=6)
CORRECTION_WINDOW = timedelta(days=35)
HISTORY_MONTHS = 12
