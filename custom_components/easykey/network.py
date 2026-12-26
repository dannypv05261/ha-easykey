"""Finds the lock on the home network, as the cloud does not tell its address."""

from __future__ import annotations

from homeassistant.components.dhcp import async_discovered_service_info
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.service_info.dhcp import DhcpServiceInfo

from .const import LOCK_MAC_PREFIX


@callback
def find_lock(hass: HomeAssistant) -> DhcpServiceInfo | None:
    """Return the only device that can be the lock, or None if there is any doubt."""
    found = [
        info
        for info in async_discovered_service_info(hass)
        if info.macaddress.startswith(LOCK_MAC_PREFIX)
    ]
    return found[0] if len(found) == 1 else None
