"""Constants for Veolia Eau customer portals."""

from datetime import timedelta

DOMAIN = "veolia_compteur"
NAME = "Veolia Compteur"
CONF_PORTAL = "portal"
DEFAULT_PORTAL = "eau.veolia.fr"
COGNITO_URL = "https://cognito-idp.eu-west-3.amazonaws.com"
VEOLIA_URL = "https://prd-ael-sirius-backend.istefr.fr"
COMMUNES_URL = "https://prd-ael-sirius-refcommunes.istefr.fr/communes-nationales"
CONF_PRICE_PER_M3 = "price_per_m3"
CONF_ANNUAL_FEE = "annual_fee"
CONF_TARIFFS = "tariff_history"
CONF_FINANCES = "finances"
CONF_AUTO_PRICE = "auto_forecast_price"
CONF_INTERVAL_HOURS = "interval_hours"
CONF_DELAY_LIMIT = "delay_limit"
INTERVAL_HOURS = ("3", "6", "12", "24")
DEFAULT_INTERVAL_HOURS = "24"
# Entries created before 1.17 may never have opened the settings form.
LEGACY_INTERVAL_HOURS = "6"
DEFAULT_DELAY_LIMIT = 4
CORRECTION_WINDOW = timedelta(days=35)
HISTORY_MONTHS = 12
