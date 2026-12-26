"""Who may create PINs and change settings, besides administrators."""

from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant.components import websocket_api
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import Context, HomeAssistant, callback
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.entity import Entity

from .const import CONF_ADMIN_ONLY, CONF_MANAGE_USERS, CONF_PIN_USERS, DOMAIN


async def async_allowed(
    hass: HomeAssistant, entry: ConfigEntry, context: Context | None, users: str
) -> bool:
    """Tell whether this is an administrator, a user of the list or an automation."""
    if context is None or context.user_id is None:
        return True
    user = await hass.auth.async_get_user(context.user_id)
    if user is None or not user.is_active:
        return False
    return user.is_admin or user.id in entry.options.get(users, [])


async def async_require(
    hass: HomeAssistant, entry: ConfigEntry, context: Context | None, users: str
) -> None:
    """Refuse anyone else, unless the integration is open to every user.

    The card's changes arrive like any other, so its users must pass here too.
    """
    if not entry.options.get(CONF_ADMIN_ONLY, True):
        return
    if not await async_allowed(hass, entry, context, users):
        raise ServiceValidationError(
            translation_domain=DOMAIN, translation_key="not_allowed"
        )


async def require_manager(entity: Entity) -> None:
    """Refuse a change by a user who may not manage the lock.

    Home Assistant lets every user control entities.
    """
    # Set by Home Assistant right before it calls the entity.
    await async_require(
        entity.hass,
        entity.coordinator.config_entry,
        entity._context,
        CONF_MANAGE_USERS,
    )


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/permissions",
        vol.Required("device_id"): str,
    }
)
@websocket_api.async_response
async def _permissions(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Tell the card what to offer its user, which only the lists decide."""
    device = dr.async_get(hass).async_get(msg["device_id"])
    entry = device and hass.config_entries.async_get_entry(device.config_entry_id)
    if entry is None or entry.domain != DOMAIN:
        connection.send_error(msg["id"], websocket_api.ERR_NOT_FOUND, "Unknown lock")
        return
    context = connection.context(msg)
    connection.send_result(
        msg["id"],
        {
            "pin": await async_allowed(hass, entry, context, CONF_PIN_USERS),
            "manage": await async_allowed(hass, entry, context, CONF_MANAGE_USERS),
        },
    )


@callback
def async_register_permissions(hass: HomeAssistant) -> None:
    """Let the card ask."""
    websocket_api.async_register_command(hass, _permissions)
