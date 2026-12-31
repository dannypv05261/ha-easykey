"""Actions for EasyKey. All but the history need permission."""

from __future__ import annotations

import re
from collections.abc import Awaitable, Callable
from typing import Any

import voluptuous as vol
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import ATTR_DEVICE_ID, ATTR_NAME, CONF_ADDRESS, CONF_EMAIL
from homeassistant.core import (
    HomeAssistant,
    ServiceCall,
    ServiceResponse,
    SupportsResponse,
    callback,
)
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import device_registry as dr

from .alerts import set_lock_options
from .const import (
    ANYONE_ELSE,
    CAME_IN_IGNORED,
    CONF_MANAGE_USERS,
    CONF_PIN_USERS,
    DOMAIN,
    KEY_TYPES,
    LOG_PAGE,
    NEW_KEYS,
    PERSONAL_KEYS,
)
from .coordinator import EasyKeyCoordinator
from .permissions import async_require

type Handler = Callable[[ServiceCall], Awaitable[ServiceResponse]]

ATTR_KEY_TYPE = "key_type"
ATTR_NUMBER = "number"
ATTR_PAGE = "page"
ATTR_SOURCE = "source"
ATTR_BEFORE = "before"
ATTR_PHONE = "phone"
ATTR_COUNTRY_CODE = "country_code"
ATTR_ACCOUNT = "account"
ATTR_IGNORED_KEYS = "ignored_keys"

NAME = vol.All(cv.string, vol.Strip, vol.Length(min=1, max=64))
DEVICE = {vol.Required(ATTR_DEVICE_ID): cv.string}
KEY = {
    **DEVICE,
    vol.Required(ATTR_KEY_TYPE): vol.In(list(KEY_TYPES)),
    vol.Required(ATTR_NUMBER): vol.All(vol.Coerce(int), vol.Range(min=0)),
}


def _one_contact(data: dict[str, Any]) -> dict[str, Any]:
    if (CONF_EMAIL in data) == (ATTR_PHONE in data):
        raise vol.Invalid("Give either an email or a phone number")
    if (ATTR_PHONE in data) != (ATTR_COUNTRY_CODE in data):
        raise vol.Invalid("A phone number needs a country code")
    return data


def _digits(value: Any) -> str:
    """Accept a number as people write it."""
    text = re.sub(r"[\s()-]", "", cv.string(value)).removeprefix("+")
    if not (text.isascii() and text.isdigit()):
        raise vol.Invalid("Use digits only")
    return text


def _find(call: ServiceCall) -> tuple[EasyKeyCoordinator, str]:
    """Return the coordinator and EasyKey ID of the chosen lock."""
    registry = dr.async_get(call.hass)
    device = registry.async_get(call.data[ATTR_DEVICE_ID])
    if isinstance(device, dr.ChildDeviceEntry):
        device = registry.async_get(device.parent_device_id)
    for domain, device_id in device.identifiers if device else ():
        if domain != DOMAIN:
            continue
        for entry in call.hass.config_entries.async_entries(DOMAIN):
            if (
                entry.state is ConfigEntryState.LOADED
                and device_id in entry.runtime_data.data
            ):
                return entry.runtime_data, device_id
    raise ServiceValidationError(
        translation_domain=DOMAIN, translation_key="lock_not_found"
    )


def _find_key(call: ServiceCall) -> tuple[EasyKeyCoordinator, str, str, int]:
    """Also check that the lock has the key, as the cloud may not."""
    coordinator, device_id = _find(call)
    kind, number = call.data[ATTR_KEY_TYPE], call.data[ATTR_NUMBER]
    keys = coordinator.data[device_id].details.keys or []
    if not any((key.kind, key.number) == (kind, number) for key in keys):
        raise ServiceValidationError(
            translation_domain=DOMAIN, translation_key="key_not_found"
        )
    return coordinator, device_id, kind, number


async def _rename_lock(call: ServiceCall) -> None:
    coordinator, device_id = _find(call)
    name = call.data[ATTR_NAME]
    await coordinator.async_command(
        device_id, lambda lock, _: coordinator.client.rename_lock(lock, name)
    )
    # Device names are only read during setup.
    call.hass.config_entries.async_schedule_reload(coordinator.config_entry.entry_id)


async def _rename_key(call: ServiceCall) -> None:
    coordinator, device_id, kind, number = _find_key(call)
    name = call.data[ATTR_NAME]
    await coordinator.async_command(
        device_id,
        lambda lock, details: coordinator.client.rename_key(
            lock, details, kind, number, name
        ),
    )


async def _create_temporary_pin(call: ServiceCall) -> ServiceResponse:
    coordinator, device_id = _find(call)
    pin = await coordinator.async_command(
        device_id, coordinator.client.create_temporary_pin
    )
    return {"pin": pin, "valid_minutes": 30}


async def _get_history(call: ServiceCall) -> ServiceResponse:
    coordinator, device_id = _find(call)
    page = call.data[ATTR_PAGE]
    activities = await coordinator.async_command(
        device_id,
        lambda lock, details: coordinator.client.get_activities(lock, details, page),
        refresh=False,
    )
    return {
        "entries": [
            {
                "event": activity.event,
                "time": activity.time.isoformat() if activity.time else None,
                "method": activity.method,
                "user": activity.name,
                ATTR_KEY_TYPE: activity.key_type,
                "key_number": activity.key_number,
            }
            for activity in reversed(activities)
        ],
        "more": len(activities) == LOG_PAGE,
    }


async def _get_messages(call: ServiceCall) -> ServiceResponse:
    coordinator, device_id = _find(call)
    messages, before = await coordinator.async_command(
        device_id,
        lambda lock, details: coordinator.client.get_messages(
            lock,
            details,
            account=call.data[ATTR_SOURCE] == "account",
            before=call.data.get(ATTR_BEFORE),
        ),
        refresh=False,
    )
    return {
        "messages": [
            {
                "type": message.kind,
                "time": message.time.isoformat() if message.time else None,
                "title": message.title,
                "text": message.text,
            }
            for message in messages
        ],
        ATTR_BEFORE: before,
    }


async def _get_account(call: ServiceCall) -> ServiceResponse:
    coordinator, _ = _find(call)
    return {ATTR_ACCOUNT: coordinator.client.username}


def _find_owned(call: ServiceCall) -> tuple[EasyKeyCoordinator, str]:
    """Also refuse an account the lock is only shared with."""
    coordinator, device_id = _find(call)
    if not coordinator.data[device_id].lock.owned:
        raise ServiceValidationError(
            translation_domain=DOMAIN, translation_key="owner_only"
        )
    return coordinator, device_id


async def _get_sharing(call: ServiceCall) -> ServiceResponse:
    coordinator, device_id = _find(call)
    lock = coordinator.data[device_id].lock
    owner = await coordinator.async_command(
        device_id, lambda lock, _: coordinator.client.get_owner(lock), refresh=False
    )
    shares = []
    if lock.owned:
        shares = await coordinator.async_command(
            device_id, coordinator.client.get_shares, refresh=False
        )
    return {
        "role": lock.access or "unknown",
        "owner": owner,
        "people": [
            {
                ATTR_NAME: share.name,
                ATTR_ACCOUNT: share.account,
                "status": share.status,
                "complete": share.complete,
            }
            for share in shares
        ],
    }


async def _share_lock(call: ServiceCall) -> None:
    coordinator, device_id = _find_owned(call)
    email = call.data[CONF_EMAIL].lower()
    if email == coordinator.client.username:
        raise ServiceValidationError(
            translation_domain=DOMAIN, translation_key="share_with_self"
        )
    await coordinator.async_command(
        device_id,
        lambda lock, details: coordinator.client.share_lock(
            lock, details, email, call.data[ATTR_NAME]
        ),
        refresh=False,
    )


async def _unshare_lock(call: ServiceCall) -> None:
    coordinator, device_id = _find_owned(call)
    removed = await coordinator.async_command(
        device_id,
        lambda lock, details: coordinator.client.unshare_lock(
            lock, details, call.data[ATTR_ACCOUNT].lower()
        ),
        refresh=False,
    )
    if not removed:
        raise ServiceValidationError(
            translation_domain=DOMAIN, translation_key="not_shared"
        )


async def _leave_lock(call: ServiceCall) -> None:
    coordinator, device_id = _find(call)
    if not coordinator.data[device_id].lock.shared:
        raise ServiceValidationError(
            translation_domain=DOMAIN, translation_key="guest_only"
        )
    await coordinator.async_command(
        device_id, lambda lock, _: coordinator.client.leave_lock(lock), refresh=False
    )
    # Setup reads the account's locks again.
    call.hass.config_entries.async_schedule_reload(coordinator.config_entry.entry_id)


async def _get_coercion_alerts(call: ServiceCall) -> ServiceResponse:
    coordinator, device_id = _find(call)
    alerts = await coordinator.async_command(
        device_id, coordinator.client.get_coercion_alerts, refresh=False
    )
    return {
        "alerts": [
            {
                ATTR_KEY_TYPE: alert.kind,
                ATTR_NUMBER: alert.number,
                "account": alert.account,
                ATTR_COUNTRY_CODE: alert.country_code,
                ATTR_NAME: alert.name,
                CONF_ADDRESS: alert.address,
            }
            for alert in alerts
        ]
    }


async def _set_coercion_alert(call: ServiceCall) -> None:
    coordinator, device_id, kind, number = _find_key(call)
    contact = {
        name: call.data[name]
        for name in (
            CONF_EMAIL,
            ATTR_PHONE,
            ATTR_COUNTRY_CODE,
            ATTR_NAME,
            CONF_ADDRESS,
        )
        if name in call.data
    }
    await coordinator.async_command(
        device_id,
        lambda lock, details: coordinator.client.set_coercion_alert(
            lock, details, kind, number, contact
        ),
    )


async def _remove_coercion_alert(call: ServiceCall) -> None:
    coordinator, device_id = _find(call)
    kind, number = call.data[ATTR_KEY_TYPE], call.data[ATTR_NUMBER]
    removed = await coordinator.async_command(
        device_id,
        lambda lock, details: coordinator.client.remove_coercion_alert(
            lock, details, kind, number
        ),
    )
    if not removed:
        raise ServiceValidationError(
            translation_domain=DOMAIN, translation_key="no_coercion_alert"
        )


async def _choose_people(call: ServiceCall) -> None:
    coordinator, device_id = _find(call)
    keys = coordinator.data[device_id].details.keys or []
    known = {f"{key.kind}_{key.number}" for key in keys} | {ANYONE_ELSE, NEW_KEYS}
    ignored = set(call.data[ATTR_IGNORED_KEYS])
    if not ignored <= known:
        raise ServiceValidationError(
            translation_domain=DOMAIN, translation_key="key_not_found"
        )
    changes = {CAME_IN_IGNORED: sorted(ignored)}
    set_lock_options(call.hass, coordinator.config_entry, device_id, changes)


def _guarded(handler: Handler, users: str) -> Handler:
    """Refuse users who are not allowed to do this with the chosen lock."""

    async def guarded(call: ServiceCall) -> ServiceResponse:
        coordinator, _ = _find(call)
        await async_require(call.hass, coordinator.config_entry, call.context, users)
        return await handler(call)

    return guarded


@callback
def async_register(hass: HomeAssistant) -> None:
    """Register the actions."""
    # Everyone who can see the lock's entities already sees its activity.
    hass.services.async_register(
        DOMAIN,
        "get_history",
        _get_history,
        vol.Schema(
            {
                **DEVICE,
                vol.Optional(ATTR_PAGE, default=1): vol.All(
                    vol.Coerce(int), vol.Range(min=1)
                ),
            }
        ),
        SupportsResponse.ONLY,
    )
    contact = {
        vol.Optional(CONF_EMAIL): vol.All(cv.string, vol.Strip, vol.Email()),
        vol.Optional(ATTR_PHONE): vol.All(_digits, vol.Length(min=4, max=15)),
        vol.Optional(ATTR_COUNTRY_CODE): vol.All(_digits, vol.Length(min=1, max=4)),
        vol.Optional(ATTR_NAME): cv.string,
        vol.Optional(CONF_ADDRESS): cv.string,
    }
    messages = {
        **DEVICE,
        vol.Optional(ATTR_SOURCE, default="lock"): vol.In(["lock", "account"]),
        vol.Optional(ATTR_BEFORE): cv.matches_regex(r"^\d{8}-\S{1,40}$"),
    }
    email = vol.All(cv.string, vol.Strip, vol.Email())
    share = {**DEVICE, vol.Required(CONF_EMAIL): email, vol.Required(ATTR_NAME): NAME}
    unshare = {**DEVICE, vol.Required(ATTR_ACCOUNT): vol.All(cv.string, vol.Strip)}
    kinds = "|".join(PERSONAL_KEYS)
    personal = cv.matches_regex(rf"^(({kinds})_\d+|{ANYONE_ELSE}|{NEW_KEYS})$")
    people = {
        **DEVICE,
        vol.Required(ATTR_IGNORED_KEYS): vol.All(cv.ensure_list, [personal]),
    }
    set_alert = vol.All({**KEY, **contact}, _one_contact)
    for name, handler, schema, response in (
        ("rename_lock", _rename_lock, {**DEVICE, vol.Required(ATTR_NAME): NAME}, False),
        ("rename_key", _rename_key, {**KEY, vol.Required(ATTR_NAME): NAME}, False),
        ("create_temporary_pin", _create_temporary_pin, DEVICE, True),
        ("get_messages", _get_messages, messages, True),
        ("get_account", _get_account, DEVICE, True),
        ("get_sharing", _get_sharing, DEVICE, True),
        ("share_lock", _share_lock, share, False),
        ("unshare_lock", _unshare_lock, unshare, False),
        ("leave_lock", _leave_lock, DEVICE, False),
        ("choose_people", _choose_people, people, False),
        ("get_coercion_alerts", _get_coercion_alerts, DEVICE, True),
        ("set_coercion_alert", _set_coercion_alert, set_alert, False),
        ("remove_coercion_alert", _remove_coercion_alert, KEY, False),
    ):
        users = CONF_PIN_USERS if name == "create_temporary_pin" else CONF_MANAGE_USERS
        hass.services.async_register(
            DOMAIN,
            name,
            _guarded(handler, users),
            vol.Schema(schema),
            SupportsResponse.ONLY if response else SupportsResponse.NONE,
        )
