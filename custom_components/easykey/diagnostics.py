"""Diagnostics for EasyKey, without account or lock identifiers."""

from __future__ import annotations

from collections import Counter
from typing import Any

from homeassistant.core import HomeAssistant

from .coordinator import EasyKeyConfigEntry


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: EasyKeyConfigEntry
) -> dict[str, Any]:
    """Return the values needed to debug the cloud's answers."""
    coordinator = entry.runtime_data
    return {
        "last_update_success": coordinator.last_update_success,
        "paused": coordinator.paused_since is not None,
        "other_device_types": coordinator.client.other_device_types,
        "locks": [
            {
                "shared": data.lock.shared,
                "online_status": data.status.online_status,
                "lock_status": data.status.lock_status,
                "battery": data.details.battery,
                "model": data.details.model,
                "firmware": data.details.firmware,
                "hardware": data.details.hardware,
                "wifi_firmware": data.details.wifi_firmware,
                "wifi_hardware": data.details.wifi_hardware,
                "wifi_model": data.details.wifi_model,
                "update_model": data.details.update_model,
                "newest_firmware": data.firmware and data.firmware.lock,
                "newest_wifi_firmware": data.firmware and data.firmware.wifi,
                "signal": data.details.signal,
                "voice": data.details.voice,
                "language": data.details.language,
                "time_zone": data.details.time_zone and str(data.details.time_zone),
                "abilities": data.details.abilities,
                "hidden": sorted(coordinator.hidden(data.lock.device_id)),
                "network_known": data.details.network is not None,
                "defence_mode": data.details.defence_mode,
                "auto_lock": data.details.auto_lock,
                "inside_deadlock": data.details.inside_deadlock,
                "security_mode": data.details.security_mode,
                "push_notifications": data.details.push_notifications,
                "coercion_alert": data.details.coercion_alert,
                "keys": (
                    None
                    if data.details.keys is None
                    else Counter(key.kind for key in data.details.keys)
                ),
                "last_event": (
                    data.last_activity.event if data.last_activity else None
                ),
            }
            for data in (coordinator.data or {}).values()
        ],
    }
