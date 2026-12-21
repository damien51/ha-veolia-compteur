"""Short-lived, single-use handoffs. Never store these in entry data or context."""

import asyncio
from collections.abc import Mapping
from dataclasses import dataclass
from time import monotonic

from .api import AuthState
from .const import CONF_PORTAL, DEFAULT_PORTAL, DOMAIN

_CACHE = f"{DOMAIN}_handoffs"


@dataclass(slots=True, repr=False)
class _Transfer:
    credentials: Mapping[str, str]
    auth: AuthState
    deadline: float
    timer: asyncio.TimerHandle


def _discard(cache, key) -> None:
    if item := cache.pop(key, None):
        item.timer.cancel()
        item.auth.clear()


def offer(hass, unique_id, credentials, auth: AuthState, *, reauth_id=None) -> None:
    """Pass a verified login to setup, or a pending challenge to this entry's UI."""
    cache = hass.data.setdefault(_CACHE, {})
    key = (unique_id, reauth_id)
    _discard(cache, key)
    now = monotonic()
    if reauth_id is not None:
        deadline = auth.pending.expires if auth.pending else now
    else:
        deadline = min(now + 60, auth.expires)
    if deadline <= now:
        auth.clear()
        return
    # Do not expose the subscription in asyncio's representation of the timer.
    timer = asyncio.get_running_loop().call_later(deadline - now, lambda: _discard(cache, key))
    cache[key] = _Transfer(credentials, auth, deadline, timer)


def same_login(previous, credentials) -> bool:
    """Entry data can also contain unrelated migration fields."""
    return (
        previous.get(CONF_PORTAL, DEFAULT_PORTAL) == credentials.get(CONF_PORTAL, DEFAULT_PORTAL)
        and previous["email"] == credentials["email"]
        and previous["password"] == credentials["password"]
    )


def claim(hass, unique_id, credentials, *, reauth_id=None) -> AuthState | None:
    """Bind to the exact portal and credentials, including after a reconfiguration."""
    item = hass.data.get(_CACHE, {}).pop((unique_id, reauth_id), None)
    if item is None:
        return None
    item.timer.cancel()
    if monotonic() < item.deadline and same_login(item.credentials, credentials):
        return item.auth
    item.auth.clear()
    return None
