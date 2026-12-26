"""Polling for EasyKey."""

from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import Awaitable, Callable
from dataclasses import asdict, dataclass, field
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed, HomeAssistantError
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .api import (
    Activity,
    EasyKeyClient,
    EasyKeyError,
    EasyKeySessionLost,
    Firmware,
    Lock,
    LockDetails,
    LockStatus,
    local_time,
    software_version,
)
from .const import (
    ALL_KEYS,
    CONF_SESSION,
    DETAIL_INTERVAL,
    DOMAIN,
    EVENT_MAX_AGE,
    FIRMWARE_INTERVAL,
    LOCKS_INTERVAL,
    LOG_PAGE,
    LOOK_BACK_PAGES,
    LOOK_BACK_PER_POLL,
    STATUS_INTERVAL,
)
from .support import alerts_on, apply, proven, unsupported

_LOGGER = logging.getLogger(__name__)

type EasyKeyConfigEntry = ConfigEntry[EasyKeyCoordinator]


@dataclass(slots=True)
class LockData:
    """Everything known about one lock."""

    lock: Lock
    status: LockStatus
    details: LockDetails = field(default_factory=LockDetails)
    firmware: Firmware | None = None
    activities: list[Activity] | None = None
    new_activities: list[Activity] = field(default_factory=list)

    @property
    def last_activity(self) -> Activity | None:
        """Return the newest entry of the activity log."""
        return self.activities[-1] if self.activities else None


@dataclass(slots=True)
class LookBack:
    """Older log pages being read to learn when each key was last used."""

    page: int = 1
    ended: bool = False
    found: dict[tuple[int | None, ...], Activity] = field(default_factory=dict)


def session_store(hass: HomeAssistant, entry_id: str) -> Store[dict[str, Any]]:
    """Return the storage that carries the session over a restart."""
    return Store(hass, 1, f"{DOMAIN}.{entry_id}", private=True)


class EasyKeyCoordinator(DataUpdateCoordinator[dict[str, LockData]]):
    """Reads lock state often, and battery and activity less often.

    EasyKey allows one signed-in device per account. When another device signs
    in, polling pauses until the user enters the password, which is never saved.
    """

    config_entry: EasyKeyConfigEntry

    def __init__(
        self, hass: HomeAssistant, entry: EasyKeyConfigEntry, client: EasyKeyClient
    ) -> None:
        """Set up polling."""
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=STATUS_INTERVAL,
        )
        self.client = client
        self.paused_since: float | None = None
        self.signed_out_here = False
        self._session_lock = asyncio.Lock()
        self._locks: list[Lock] = []
        self._locks_due: float | None = None
        self._details_due: dict[str, float] = {}
        self._firmware_due: dict[str, float] = {}
        self._store = session_store(hass, entry.entry_id)
        self._saved: dict[str, Any] = {}
        # Per lock: "keys" with log times, and "read_to", the newest entry included.
        self._last_used: dict[str, dict[str, Any]] = {}
        self._look_back: dict[str, LookBack] = {}
        # Per lock: what events have "proven", and the entities "hidden" for it.
        self._support: dict[str, dict[str, list[str]]] = {}

    def _pause(self) -> None:
        self.paused_since = time.time()
        self.config_entry.async_start_reauth(self.hass)

    async def async_sign_out(self) -> None:
        """Free the account for another device, now rather than when it signs in."""
        async with self._session_lock:
            self.signed_out_here = True
            self._pause()
            try:
                await self.client.sign_out()
            except EasyKeyError as err:
                _LOGGER.warning("EasyKey did not confirm the sign-out: %s", err)
            await self._save()
        self.async_update_listeners()

    async def _async_setup(self) -> None:
        saved = await self._store.async_load()
        if new := self.config_entry.data.get(CONF_SESSION):
            # The sign-in form leaves it here; move it to where it gets renewed.
            saved = {**(saved or {}), "session": new, "paused_since": None, "locks": []}
            await self._store.async_save(saved)
            data = {
                k: v for k, v in self.config_entry.data.items() if k != CONF_SESSION
            }
            self.hass.config_entries.async_update_entry(self.config_entry, data=data)
        if not saved:
            raise ConfigEntryAuthFailed("Not signed in")
        self._saved = saved
        self.client.restore_session(saved["session"])
        self._locks = [Lock(**lock) for lock in saved["locks"]]
        # Copies, or a change would look saved already.
        self._last_used = dict(saved.get("last_used", {}))
        self._support = dict(saved.get("support", {}))
        if saved["paused_since"] is not None:
            self._pause()

    async def _save(self) -> None:
        state = {
            "session": self.client.session,
            "paused_since": self.paused_since,
            "locks": [asdict(lock) for lock in self._locks],
            "last_used": dict(self._last_used),
            "support": dict(self._support),
        }
        if state != self._saved:
            self._saved = state
            await self._store.async_save(state)

    async def _async_update_data(self) -> dict[str, LockData]:
        # Without the lock, a poll during a sign-out would use the ended session.
        async with self._session_lock:
            return await self._poll()

    async def _poll(self) -> dict[str, LockData]:
        if self.paused_since is not None:
            return self._last_known()
        try:
            await self._read_locks()
            return {lock.device_id: await self._read(lock) for lock in self._locks}
        except EasyKeySessionLost as err:
            _LOGGER.info("The EasyKey session ended, pausing: %s", err)
            self._pause()
            return self._last_known()
        except EasyKeyError as err:
            raise UpdateFailed(str(err)) from err
        finally:
            await self._save()

    async def _read_locks(self) -> None:
        now = time.monotonic()
        if self._locks_due is None:
            self._locks = await self.client.get_locks()
            if not self._locks:
                raise UpdateFailed("The cloud listed no lock; trying again")
        elif now < self._locks_due:
            return
        else:
            try:
                await self._look_for_other_locks()
            except EasyKeySessionLost:
                raise
            except EasyKeyError as err:
                _LOGGER.debug("Could not look for new locks: %s", err)
        self._locks_due = now + LOCKS_INTERVAL.total_seconds()

    async def _look_for_other_locks(self) -> None:
        locks = {lock.device_id: lock for lock in await self.client.get_locks()}
        known = {lock.device_id for lock in self._locks}
        # An empty list is more likely a fault than every lock being gone.
        if not locks:
            return
        if locks.keys() == known:
            # The owner can have changed.
            self._locks = list(locks.values())
            return
        for device_id in locks.keys() - known:
            # One that does not answer yet would fail the setup of all.
            await self.client.get_status(locks[device_id])
        # The entities are made during setup.
        self.hass.config_entries.async_schedule_reload(self.config_entry.entry_id)

    def _last_known(self) -> dict[str, LockData]:
        return self.data or {
            lock.device_id: LockData(lock, LockStatus(None, None))
            for lock in self._locks
        }

    async def _read(self, lock: Lock) -> LockData:
        previous = (self.data or {}).get(lock.device_id)
        status = await self.client.get_status(lock)
        data = LockData(lock, status)
        if previous:
            data.details, data.activities = previous.details, previous.activities
            data.firmware = previous.firmware
        changed = previous is None or previous.status.unlocked != status.unlocked
        now = time.monotonic()
        try:
            if changed or now >= self._details_due.get(lock.device_id, 0):
                data.details = await self.client.get_details(lock)
                self._details_due[lock.device_id] = (
                    now + DETAIL_INTERVAL.total_seconds()
                )
            if data.details.record_id:
                activities = await self.client.get_activities(lock, data.details)
                seen = None
                if data.activities is not None:
                    seen = {activity.record for activity in data.activities}
                data.new_activities = new_activities(seen, activities)
                data.activities = activities
                try:
                    await self._read_last_used(data, look_back=previous is not None)
                finally:
                    self._update_support(data)
        except EasyKeySessionLost:
            raise
        except EasyKeyError as err:
            # Lock state matters more than battery and activity.
            _LOGGER.debug("Could not read lock details: %s", err)
        if previous and (
            software_version(previous.details) != software_version(data.details)
        ):
            if data.firmware:
                # The check below can fail, and the old offer may now be a downgrade.
                data.firmware = self.client.still_newer(data.firmware, data.details)
            self._firmware_due[lock.device_id] = 0
        await self._read_firmware(data, now)
        if data.new_activities:
            # Activity can mean a changed setting or key.
            self._details_due[lock.device_id] = 0
        return data

    async def _read_last_used(self, data: LockData, *, look_back: bool) -> None:
        """Note when each key last opened the lock, also while this was not running."""
        device_id = data.lock.device_id
        known = self._last_used.get(device_id, {"read_to": 0, "keys": {}})
        back = self._look_back.setdefault(device_id, LookBack())
        page = data.activities or []
        if back.page == 1:
            back.ended = len(page) < LOG_PAGE
        back.found.update({activity.record: activity for activity in page})
        try:
            for _ in range(LOOK_BACK_PER_POLL if look_back else 0):
                if _looked_back(back, known["read_to"], data.details):
                    break
                page = await self.client.get_activities(
                    data.lock, data.details, back.page + 1
                )
                back.page += 1
                back.ended = len(page) < LOG_PAGE
                back.found.update({activity.record: activity for activity in page})
        finally:
            used = _last_used(known["keys"], back)
            for key in data.details.keys or []:
                seen = local_time(
                    used.get(f"{key.kind}_{key.number}"), data.details.time_zone
                )
                key.last_used = seen.isoformat() if seen else None
        if _looked_back(back, known["read_to"], data.details):
            newest = max((record[0] or 0 for record in back.found), default=0)
            self._last_used[device_id] = {
                "read_to": max(newest, known["read_to"]),
                "keys": used,
            }
            del self._look_back[device_id]

    def hidden(self, device_id: str) -> set[str]:
        """Return the keys of entities this lock has no use for."""
        return set(self._support.get(device_id, {}).get("hidden", ()))

    def _update_support(self, data: LockData) -> None:
        device_id = data.lock.device_id
        known = self._support.get(device_id, {"proven": [], "hidden": []})
        back = self._look_back.get(device_id)
        activities = [*(data.activities or []), *(back.found.values() if back else ())]
        seen = {*known["proven"], *proven(activity.event for activity in activities)}
        old = set(known["hidden"])
        new = unsupported(data.details, seen)
        if new is None:
            new = old
        elif new != old:
            alerts = alerts_on(self.config_entry, device_id)
            apply(self.hass, device_id, old, new, alerts)
        self._support[device_id] = {"proven": sorted(seen), "hidden": sorted(new)}

    async def _read_firmware(self, data: LockData, now: float) -> None:
        # The app offers updates only to the owner of the lock.
        lock = data.lock
        if (
            lock.shared
            or not data.details.firmware
            or now < self._firmware_due.get(lock.device_id, 0)
        ):
            return
        self._firmware_due[lock.device_id] = now + FIRMWARE_INTERVAL.total_seconds()
        try:
            data.firmware = await self.client.get_firmware(lock, data.details)
        except EasyKeySessionLost:
            raise
        except EasyKeyError as err:
            _LOGGER.debug("Could not check for firmware: %s", err)

    async def async_command[T](
        self,
        device_id: str,
        command: Callable[[Lock, LockDetails], Awaitable[T]],
        *,
        refresh: bool = True,
    ) -> T:
        """Run a cloud command, then read the lock again if it changed something."""
        async with self._session_lock:
            data = (self.data or {}).get(device_id)
            if self.paused_since is not None:
                raise HomeAssistantError(
                    translation_domain=DOMAIN, translation_key="signed_out"
                )
            if data is None or not data.details.record_id:
                raise HomeAssistantError(
                    translation_domain=DOMAIN, translation_key="not_ready"
                )
            try:
                result = await command(data.lock, data.details)
            except EasyKeySessionLost as err:
                self._pause()
                self.async_update_listeners()
                raise HomeAssistantError(
                    translation_domain=DOMAIN, translation_key="signed_out"
                ) from err
            except EasyKeyError as err:
                raise HomeAssistantError(
                    translation_domain=DOMAIN,
                    translation_key="command_failed",
                    translation_placeholders={"error": str(err)},
                ) from err
            finally:
                await self._save()
            if refresh:
                self._details_due[device_id] = 0
        if refresh:
            await self.async_refresh()
        return result


def new_activities(
    seen: set[tuple[Any, ...]] | None, current: list[Activity]
) -> list[Activity]:
    """Return entries that were not seen before, leaving out old ones."""
    if seen is None:
        return []
    oldest = dt_util.utcnow() - EVENT_MAX_AGE
    return [
        activity
        for activity in current
        if activity.record not in seen and activity.time and activity.time >= oldest
    ]


def _last_used(known: dict[str, int], back: LookBack) -> dict[str, int]:
    """Return the log time of each key's last use."""
    used = dict(known)
    for activity in sorted(back.found.values(), key=lambda a: a.record[0] or 0):
        key = f"{activity.key_type}_{activity.key_number}"
        if activity.key_type is None or not activity.record[0]:
            continue
        if activity.event == "unlocked":
            used[key] = activity.record[0]
        elif activity.event in ("key_added", "key_deleted"):
            # The number now belongs to nobody, or to somebody else.
            for old in list(used):
                if old == key or (
                    activity.key_number == ALL_KEYS
                    and old.startswith(f"{activity.key_type}_")
                ):
                    del used[old]
    return used


def _looked_back(back: LookBack, read_to: int, details: LockDetails) -> bool:
    """Return whether older pages have nothing to add."""
    if back.ended or back.page >= LOOK_BACK_PAGES:
        return True
    if min(record[0] or 0 for record in back.found) <= read_to:
        return True
    used = _last_used({}, back)
    return details.keys is not None and all(
        f"{key.kind}_{key.number}" in used for key in details.keys
    )
