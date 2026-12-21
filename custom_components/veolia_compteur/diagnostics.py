"""Export an allowlist of health counters without credentials or readings."""

from homeassistant.core import HomeAssistant

from . import VeoliaEntry
from .const import CONF_TARIFFS


async def async_get_config_entry_diagnostics(hass: HomeAssistant, entry: VeoliaEntry) -> dict:
    """Never include account identifiers, raw errors, prices or vacation dates."""
    coordinator = getattr(entry, "runtime_data", None)
    if coordinator is None:
        return {"loaded": False}
    data = coordinator.data
    days = data.daily_volumes if data else {}
    return {
        "loaded": True,
        "last_update_success": coordinator.last_update_success,
        "consecutive_failures": coordinator.consecutive_failures,
        "last_error_type": coordinator.last_failure,
        "authentication": coordinator.auth_report(),
        "readings": len(days),
        "first_day": min(days).isoformat() if days else None,
        "last_day": max(days).isoformat() if days else None,
        "missing_days": data.audit["history_gaps"] if data else None,
        "dated_tariffs": len(entry.options.get(CONF_TARIFFS, {})),
    }
