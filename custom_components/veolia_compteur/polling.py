"""Local scheduling only. Never send the slot or its seed to Veolia."""

import asyncio
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from time import monotonic
from zlib import crc32

from .const import CONF_INTERVAL_HOURS, DOMAIN, INTERVAL_HOURS, LEGACY_INTERVAL_HOURS

MANUAL_COOLDOWN = 300
_BACKOFF = f"{DOMAIN}_backoff"


@dataclass(slots=True)
class Backoff:
    """Keep only counters across HA setup retries, never credentials or payloads."""

    retry_at: float = 0.0
    failures: int = 0
    cleanup: asyncio.TimerHandle | None = None

    @classmethod
    def for_entry(cls, hass, entry_id):
        return hass.data.get(_BACKOFF, {}).get(entry_id, cls())

    def defer(self, hass, entry_id, seconds: int) -> None:
        cache = hass.data.setdefault(_BACKOFF, {})
        self.retry_at = max(self.retry_at, monotonic() + seconds)
        if self.cleanup:
            self.cleanup.cancel()
        cache[entry_id] = self
        # A failed setup destroys its coordinator. Preserve the counter through the
        # retry, but release it if the entry was removed or disabled in the meantime.
        self.cleanup = asyncio.get_running_loop().call_later(
            self.retry_at - monotonic() + 3600, lambda: cache.pop(entry_id, None)
        )

    def success(self, hass, entry_id) -> None:
        self.failures = 0
        if self.retry_at <= monotonic():
            if self.cleanup:
                self.cleanup.cancel()
                self.cleanup = None
            hass.data.get(_BACKOFF, {}).pop(entry_id, None)
            self.retry_at = 0.0


def interval_hours(options) -> int:
    """Keep the original default when an older entry has no explicit setting."""
    value = str(options.get(CONF_INTERVAL_HOURS, LEGACY_INTERVAL_HOURS))
    return int(value) if value in ("1", *INTERVAL_HOURS) else int(LEGACY_INTERVAL_HOURS)


def next_delay(now: datetime, hours: int, entry_id: str) -> timedelta:
    """Anchor a daily sweep to local time. Distribute by HA's random entry ID."""
    offset = crc32(entry_id.encode()) % (4 * 3600)
    anchor = now.replace(hour=8, minute=0, second=0, microsecond=0) + timedelta(seconds=offset)
    utc = now.astimezone(UTC)
    if hours == 24:
        # A load or manual sweep today already covered this calendar day.
        return (anchor + timedelta(days=1)).astimezone(UTC) - utc
    period = timedelta(hours=hours)
    delay = (anchor.astimezone(UTC) - utc) % period
    # Avoid a second fetch after a restart or button press near a slot.
    return delay if delay >= timedelta(seconds=MANUAL_COOLDOWN) else delay + period


def retry_delay(failures: int, retry_after: int | None, entry_id: str) -> int:
    """Increase from 15 minutes to a day; the provider's limit takes precedence."""
    delay = min(86400, 900 * 2 ** min(7, max(0, failures - 1)))
    return max(delay, retry_after or 0) + crc32(entry_id.encode()) % 60
