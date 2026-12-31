"""Alerts that people turn off for their own phones, whatever the others get."""

from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant.components import websocket_api
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import device_registry as dr

from .alerts import muted_alerts, phone_owner
from .const import ALERTS, CONF_MUTED, CONF_PHONES, DOMAIN


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/my_alerts",
        vol.Required("device_id"): str,
        # Only what changes, so that two quick changes do not undo each other.
        vol.Optional("change"): {vol.In(ALERTS): bool},
    }
)
@websocket_api.async_response
async def _my_alerts(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Return what the user turned off, after changing it if asked to.

    It needs no permission, as it is only about the phones of this same user.
    """
    users = {user.id for user in await hass.auth.async_get_users()}
    device = dr.async_get(hass).async_get(msg["device_id"])
    entry = device and hass.config_entries.async_get_entry(device.config_entry_id)
    lock_id = None
    if entry and entry.domain == DOMAIN and entry.state is ConfigEntryState.LOADED:
        ids = {value for domain, value in device.identifiers if domain == DOMAIN}
        lock_id = next(iter(ids & entry.runtime_data.data.keys()), None)
    if lock_id is None:
        connection.send_error(msg["id"], websocket_api.ERR_NOT_FOUND, "Unknown lock")
        return
    user_id = connection.user.id
    if change := msg.get("change"):
        # Users who were deleted since are left out.
        muted = {
            k: v for k, v in entry.options.get(CONF_MUTED, {}).items() if k in users
        }
        mine = set(muted_alerts(entry, user_id, lock_id))
        mine -= {alert for alert, on in change.items() if on}
        mine |= {alert for alert, on in change.items() if not on}
        muted[user_id] = {**muted.get(user_id, {}), lock_id: sorted(mine)}
        hass.config_entries.async_update_entry(
            entry, options={**entry.options, CONF_MUTED: muted}
        )
    phones = entry.options.get(CONF_PHONES, [])
    connection.send_result(
        msg["id"],
        {
            "muted": muted_alerts(entry, user_id, lock_id),
            "phones": sum(phone_owner(hass, phone) == user_id for phone in phones),
        },
    )


@callback
def async_register_my_alerts(hass: HomeAssistant) -> None:
    """Let the card ask, and change it."""
    websocket_api.async_register_command(hass, _my_alerts)
