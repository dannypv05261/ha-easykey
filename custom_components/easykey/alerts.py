"""Notifications to phones about the lock, each with its own switch."""

from __future__ import annotations

import logging
import time
from datetime import time as clock_time
from datetime import timedelta
from typing import Any, NamedTuple

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.importlib import async_import_module
from homeassistant.helpers.storage import Store
from homeassistant.helpers.translation import async_get_translations
from homeassistant.util import dt as dt_util

from .api import Activity
from .const import (
    ALARMS,
    ALARMS_RING,
    ALERTS,
    ALL_KEYS,
    ANYONE_ELSE,
    BATTERY_LEVEL,
    CAME_IN_IGNORED,
    CONF_ALERTS,
    CONF_MUTED,
    CONF_PHONES,
    DOMAIN,
    INSIDE_METHODS,
    NEW_KEYS,
    OFFLINE_DELAY,
    PERSONAL_KEYS,
    QUIET_END,
    QUIET_HOURS,
    QUIET_START,
    SPECIAL_PINS,
    UNLOCKED_MINUTES,
)
from .coordinator import EasyKeyConfigEntry, LockData, new_activities
from .support import alerts_on

_LOGGER = logging.getLogger(__name__)

EVENT_NAME = (
    f"component.{DOMAIN}.entity.event.activity.state_attributes.event_type.state."
)
SIGNED_OUT = (
    "Home Assistant was signed out of EasyKey. "
    "Lock alerts stop until you sign in again."
)
DIRECTIONS = {"came_in": "Someone came in", "went_out": "Someone went out"}
KEY_KINDS = {"card": "access key", "pin": "PIN code"}
# A battery reading that goes up and down a little must not alert again.
BATTERY_MARGIN = 5
# A reading this high always means new batteries.
BATTERY_NEW = 95
# Longer than this without a good poll means the door may have moved unseen.
GAP = timedelta(minutes=5)
SAVE_DELAY = 5
# A phone without a connection still gets the alert later, for up to a day.
LOUD = {"ttl": 86400, "priority": "high"}
# Android goes by the channel, iPhones by the rest.
SILENT = {
    **LOUD,
    "channel": "Quiet lock alerts",
    "importance": "low",
    "push": {"interruption-level": "passive", "sound": "none"},
}


class Message(NamedTuple):
    """One notification."""

    title: str
    text: str
    silent: bool
    alert: str
    locks: tuple[str, ...]


def phone_owner(hass: HomeAssistant, phone: str) -> str | None:
    """Return the ID of the user who is signed in to the app on this device."""
    device = dr.async_get(hass).async_get(phone)
    entry = device and hass.config_entries.async_get_entry(device.config_entry_id)
    return entry.data.get("user_id") if entry else None


def muted_alerts(
    entry: EasyKeyConfigEntry, user_id: str | None, lock_id: str
) -> list[str]:
    """Return the alerts of a lock that this user turned off for themselves."""
    return entry.options.get(CONF_MUTED, {}).get(user_id, {}).get(lock_id, [])


def alerts_store(hass: HomeAssistant, entry_id: str) -> Store[dict[str, Any]]:
    """Return the storage that stops a restart from repeating alerts."""
    return Store(hass, 1, f"{DOMAIN}.alerts.{entry_id}")


def lock_options(entry: EasyKeyConfigEntry, device_id: str) -> dict[str, Any]:
    """Return the alert settings of a lock."""
    options = {
        **dict.fromkeys(ALERTS, False),
        UNLOCKED_MINUTES: 10,
        BATTERY_LEVEL: 20,
        CAME_IN_IGNORED: [],
        QUIET_HOURS: False,
        QUIET_START: "23:00:00",
        QUIET_END: "07:00:00",
        ALARMS_RING: True,
        **entry.options.get(CONF_ALERTS, {}).get(device_id, {}),
    }
    if not alerts_on(entry, device_id):
        options.update(dict.fromkeys(ALERTS, False))
    return options


def _silent(options: dict[str, Any], alert: str) -> bool:
    if not options[QUIET_HOURS] or (alert in ALARMS and options[ALARMS_RING]):
        return False
    start = clock_time.fromisoformat(options[QUIET_START])
    end = clock_time.fromisoformat(options[QUIET_END])
    now = dt_util.now().time()
    if start <= end:
        return start <= now < end
    return now >= start or now < end


def _alert(activity: Activity) -> str:
    if activity.event != "unlocked":
        return activity.event
    return "went_out" if activity.method in INSIDE_METHODS else "came_in"


def _person(activity: Activity) -> str:
    """Return the key as the list of ignored keys has it."""
    kind, number = activity.key_type, activity.key_number
    if kind not in PERSONAL_KEYS or (kind == "pin" and number in SPECIAL_PINS):
        return ANYONE_ELSE
    return f"{kind}_{number}"


def _still_ignored(ignored: set[str], activity: Activity) -> set[str]:
    """Follow a key that now belongs to nobody, or to somebody else."""
    if activity.event not in ("key_added", "key_deleted"):
        return ignored
    if activity.key_number == ALL_KEYS:
        return {k for k in ignored if not k.startswith(f"{activity.key_type}_")}
    key = _person(activity)
    if activity.event == "key_added" and NEW_KEYS in ignored and key != ANYONE_ELSE:
        return ignored | {key}
    return ignored - {f"{activity.key_type}_{activity.key_number}"}


def _key(key_type: str, number: int) -> str:
    if key_type == "pin" and number in SPECIAL_PINS:
        return SPECIAL_PINS[number]
    kind = KEY_KINDS.get(key_type, key_type)
    return f"all {kind}s" if number == ALL_KEYS else f"{kind} {number}"


@callback
def set_lock_options(
    hass: HomeAssistant,
    entry: EasyKeyConfigEntry,
    device_id: str,
    changes: dict[str, Any],
) -> None:
    """Change alert settings of a lock."""
    alerts = entry.options.get(CONF_ALERTS, {})
    lock = {**alerts.get(device_id, {}), **changes}
    hass.config_entries.async_update_entry(
        entry, options={**entry.options, CONF_ALERTS: {**alerts, device_id: lock}}
    )


class Alerts:
    """Watches the locks after each poll and notifies the chosen phones."""

    def __init__(self, hass: HomeAssistant, entry: EasyKeyConfigEntry) -> None:
        """Prepare for one EasyKey account."""
        self._hass = hass
        self._entry = entry
        self._coordinator = entry.runtime_data
        self._store = alerts_store(hass, entry.entry_id)
        self._state: dict[str, Any] = {}
        self._names: dict[str, str] = {}

    async def async_start(self) -> None:
        """Start watching."""
        self._state = await self._store.async_load() or {}
        self._names = await async_get_translations(
            self._hass, self._hass.config.language, "entity", [DOMAIN]
        )
        self._entry.async_on_unload(self._coordinator.async_add_listener(self._check))
        self._check()

    async def async_stop(self) -> None:
        """Save now, as the delayed save may not run anymore."""
        await self._store.async_save(self._state)

    @callback
    def _check(self) -> None:
        messages: list[Message] = []
        if self._coordinator.paused_since is not None:
            self._signed_out(messages)
        elif self._coordinator.last_update_success:
            self._state["signed_out"] = False
            for device_id, data in self._coordinator.data.items():
                title = self._name(device_id, data)
                options = lock_options(self._entry, device_id)
                messages += [
                    Message(title, text, _silent(options, alert), alert, (device_id,))
                    for alert, text in self._lock(device_id, data)
                ]
        self._store.async_delay_save(lambda: self._state, SAVE_DELAY)
        if messages:
            self._entry.async_create_task(self._hass, self._send(messages))

    def _signed_out(self, messages: list[Message]) -> None:
        if self._state.get("signed_out"):
            return
        self._state["signed_out"] = True
        # Whoever pressed the button already knows.
        if self._coordinator.signed_out_here:
            return
        locks = {
            lock: lock_options(self._entry, lock) for lock in self._coordinator.data
        }
        if wanted := {
            k: options for k, options in locks.items() if options["signed_out"]
        }:
            silent = all(_silent(options, "signed_out") for options in wanted.values())
            messages.append(
                Message("EasyKey", SIGNED_OUT, silent, "signed_out", tuple(wanted))
            )

    def _lock(self, device_id: str, data: LockData) -> list[tuple[str, str]]:
        options = lock_options(self._entry, device_id)
        state = self._state.setdefault(device_id, {})
        now = time.time()
        if now - state.get("checked", 0) > GAP.total_seconds():
            # "offline" stays, to still tell when the lock is back.
            for key in ("unlocked_since", "left_unlocked", "offline_since"):
                state.pop(key, None)
        state["checked"] = now
        activities = []
        ignored = set(options[CAME_IN_IGNORED])
        unwanted = set()
        if data.activities is not None:
            # Saved, so that nothing is missed or repeated around a restart.
            told = state.get("told")
            seen = None if told is None else {tuple(record) for record in told}
            activities = new_activities(seen, data.activities)
            state["told"] = [activity.record for activity in data.activities]
            for activity in data.activities if seen is not None else ():
                # Also those too old for an alert, from while this was not running.
                if activity.record in seen:
                    continue
                ignored = _still_ignored(ignored, activity)
                if _alert(activity) == "came_in" and _person(activity) in ignored:
                    unwanted.add(activity.record)
        if data.details.keys is not None:
            keys = {f"{key.kind}_{key.number}" for key in data.details.keys}
            # The list of keys is read after the log, so it can lack the newest.
            added = {
                _person(activity)
                for activity in data.activities or []
                if activity.event == "key_added"
            }
            ignored &= {*keys, *added, ANYONE_ELSE, NEW_KEYS}
        if ignored != set(options[CAME_IN_IGNORED]):
            changes = {CAME_IN_IGNORED: sorted(ignored)}
            set_lock_options(self._hass, self._entry, device_id, changes)
        texts = [
            (_alert(activity), self._describe(activity))
            for activity in activities
            if activity.event != "low_battery"
            and activity.record not in unwanted
            and options.get(_alert(activity))
        ]

        if data.status.online:
            state["offline_since"] = None
            if state.pop("offline", False) and options["offline"]:
                texts.append(("offline", "The lock is back online"))
        else:
            since = state.get("offline_since") or now
            state["offline_since"] = since
            if (
                options["offline"]
                and not state.get("offline")
                and now - since >= OFFLINE_DELAY.total_seconds()
            ):
                state["offline"] = True
                texts.append(("offline", "The lock is offline"))

        if data.status.unlocked:
            since = state.get("unlocked_since") or now
            state["unlocked_since"] = since
            minutes = int(options[UNLOCKED_MINUTES])
            if (
                options["left_unlocked"]
                and not state.get("left_unlocked")
                and now - since >= minutes * 60
            ):
                state["left_unlocked"] = True
                unit = "minute" if minutes == 1 else "minutes"
                text = f"The door has been unlocked for {minutes} {unit}"
                texts.append(("left_unlocked", text))
        elif data.status.unlocked is False:
            state["unlocked_since"] = None
            state["left_unlocked"] = False

        battery, level = data.details.battery, options[BATTERY_LEVEL]
        warned = any(activity.event == "low_battery" for activity in activities)
        if warned or (battery is not None and battery < level):
            if options["battery"] and not state.get("battery"):
                state["battery"] = True
                state["battery_at"] = battery
                known = "" if battery is None else f": {battery}%"
                texts.append(("battery", f"Low battery{known}"))
        elif battery is not None and state.get("battery"):
            # The lock can warn while the reading is above the limit, so a reading
            # above the limit alone does not mean new batteries.
            if state.get("battery_at") is None:
                state["battery_at"] = battery
            low = max(level, state["battery_at"])
            if battery >= min(low + BATTERY_MARGIN, BATTERY_NEW):
                state["battery"] = False
        return texts

    def _name(self, device_id: str, data: LockData) -> str:
        device = dr.async_get(self._hass).async_get_device_by_identifier(
            (DOMAIN, device_id), self._entry.entry_id
        )
        return (device and (device.name_by_user or device.name)) or data.lock.name

    def _describe(self, activity: Activity) -> str:
        text = DIRECTIONS.get(_alert(activity)) or self._names.get(
            EVENT_NAME + activity.event, activity.event
        )
        who = activity.name
        if not who and activity.key_type and activity.key_number is not None:
            who = _key(activity.key_type, activity.key_number)
        if who := who or (activity.method or "").replace("_", " "):
            text += f": {who}"
        return f"{text} at {activity.time:%H:%M}" if activity.time else text

    async def _send(self, messages: list[Message]) -> None:
        phones = self._entry.options.get(CONF_PHONES, [])
        if not phones:
            return
        # Loaded late: Home Assistant may run without its mobile app integration.
        app = await async_import_module(
            self._hass, "homeassistant.components.mobile_app.util"
        )

        for phone in phones:
            owner = phone_owner(self._hass, phone)
            wanted = [
                message
                for message in messages
                if any(
                    message.alert not in muted_alerts(self._entry, owner, lock)
                    for lock in message.locks
                )
            ]
            if not wanted:
                continue
            # One phone must not keep the others from being told.
            try:
                webhook_id = app.webhook_id_from_device_id(self._hass, phone)
                service = webhook_id and app.get_notify_service(self._hass, webhook_id)
            except Exception as err:  # noqa: BLE001
                _LOGGER.error("Could not look up a device: %s", type(err).__name__)
                continue
            if not service:
                _LOGGER.warning("A device chosen for lock alerts cannot be notified")
                continue
            for message in wanted:
                try:
                    await self._hass.services.async_call(
                        "notify",
                        service,
                        {
                            "target": webhook_id,
                            "title": message.title,
                            "message": message.text,
                            "data": SILENT if message.silent else LOUD,
                        },
                        blocking=True,
                    )
                except Exception as err:  # noqa: BLE001
                    # The error's text can hold the phone's secret webhook ID.
                    _LOGGER.error(
                        "Could not send a lock alert to a device: %s",
                        type(err).__name__,
                    )
