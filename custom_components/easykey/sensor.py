"""Battery, activity and keys for EasyKey."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import asdict, dataclass
from datetime import datetime
from typing import Any, ClassVar

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import (
    PERCENTAGE,
    SIGNAL_STRENGTH_DECIBELS_MILLIWATT,
    EntityCategory,
)
from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.helpers.device_registry import format_mac
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.event import async_call_later
from homeassistant.helpers.importlib import async_import_module

from .api import Activity, Key
from .const import (
    CONF_DIRECTION_TIMEOUTS,
    DIRECTION_TIMEOUT,
    EVENTS,
    LANGUAGES,
    OTHER_EVENT,
    SPECIAL_PINS,
)
from .coordinator import EasyKeyConfigEntry, LockData
from .entity import EasyKeyAccountEntity, EasyKeyEntity

PARALLEL_UPDATES = 0

METHOD_LABELS = {
    "card": "Access key",
    "pin": "PIN code",
    "temporary_pin": "Temporary PIN",
}


def _activity(data: LockData, key: str) -> Any:
    activity: Activity | None = data.last_activity
    return getattr(activity, key) if activity else None


def _last_unlock(data: LockData) -> Activity | None:
    unlocks = (a for a in reversed(data.activities or []) if a.event == "unlocked")
    return next(unlocks, None)


def _last_unlocked_by(data: LockData) -> str | None:
    """Return the key or method, such as "Fingerprint 3"."""
    activity = _last_unlock(data)
    if activity is None or activity.method is None:
        return None
    if activity.key_type == "pin" and activity.key_number in SPECIAL_PINS:
        return SPECIAL_PINS[activity.key_number]
    label = METHOD_LABELS.get(
        activity.method, activity.method.replace("_", " ").capitalize()
    )
    number = activity.key_number
    return label if number is None else f"{label} {number}"


def _last_unlocked_name(data: LockData) -> str | None:
    """Return the name given to the key, or else what the key or method is."""
    activity = _last_unlock(data)
    return (activity and activity.name) or _last_unlocked_by(data)


def _keys(data: LockData, kind: str) -> list[Key] | None:
    if data.details.keys is None:
        return None
    return sorted(
        (key for key in data.details.keys if key.kind == kind),
        key=lambda key: key.number,
    )


def _key_sensor(key: str, kind: str) -> EasyKeySensorDescription:
    return EasyKeySensorDescription(
        key=key,
        translation_key=key,
        entity_category=EntityCategory.DIAGNOSTIC,
        value=lambda data: None if (k := _keys(data, kind)) is None else len(k),
        attributes=lambda data: {
            "keys": [
                {
                    name: value
                    for name, value in asdict(k).items()
                    if name != "kind" and value is not None
                }
                for k in _keys(data, kind) or []
            ]
        },
    )


@dataclass(frozen=True, kw_only=True)
class EasyKeySensorDescription(SensorEntityDescription):
    """Describes a sensor."""

    value: Callable[[LockData], str | int | datetime | None]
    attributes: Callable[[LockData], dict[str, Any]] | None = None


DESCRIPTIONS = (
    EasyKeySensorDescription(
        key="battery",
        device_class=SensorDeviceClass.BATTERY,
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
        value=lambda data: data.details.battery,
    ),
    EasyKeySensorDescription(
        key="last_activity",
        translation_key="last_activity",
        device_class=SensorDeviceClass.ENUM,
        options=[*dict.fromkeys(EVENTS.values()), OTHER_EVENT],
        value=lambda data: _activity(data, "event"),
        attributes=lambda data: {
            "method": _activity(data, "method"),
            "user": _activity(data, "name"),
            "key_number": _activity(data, "key_number"),
        },
    ),
    EasyKeySensorDescription(
        key="last_unlocked_by",
        translation_key="last_unlocked_by",
        value=_last_unlocked_by,
    ),
    EasyKeySensorDescription(
        key="last_unlocked_name",
        translation_key="last_unlocked_name",
        value=_last_unlocked_name,
    ),
    EasyKeySensorDescription(
        key="last_activity_time",
        translation_key="last_activity_time",
        device_class=SensorDeviceClass.TIMESTAMP,
        value=lambda data: _activity(data, "time"),
    ),
    EasyKeySensorDescription(
        key="network",
        translation_key="network",
        entity_category=EntityCategory.DIAGNOSTIC,
        value=lambda data: data.details.network,
    ),
    EasyKeySensorDescription(
        key="signal",
        translation_key="signal",
        device_class=SensorDeviceClass.SIGNAL_STRENGTH,
        native_unit_of_measurement=SIGNAL_STRENGTH_DECIBELS_MILLIWATT,
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
        value=lambda data: data.details.signal,
    ),
    EasyKeySensorDescription(
        key="voice",
        translation_key="voice",
        device_class=SensorDeviceClass.ENUM,
        options=["silent", "low", "high"],
        entity_category=EntityCategory.DIAGNOSTIC,
        value=lambda data: data.details.voice,
    ),
    EasyKeySensorDescription(
        key="language",
        translation_key="language",
        entity_category=EntityCategory.DIAGNOSTIC,
        value=lambda data: LANGUAGES.get(
            data.details.language or "", data.details.language
        ),
    ),
    EasyKeySensorDescription(
        key="owner",
        translation_key="owner",
        entity_category=EntityCategory.DIAGNOSTIC,
        value=lambda data: data.lock.owner,
    ),
    EasyKeySensorDescription(
        key="access",
        translation_key="access",
        device_class=SensorDeviceClass.ENUM,
        options=["owner", "guest"],
        entity_category=EntityCategory.DIAGNOSTIC,
        value=lambda data: data.lock.access,
    ),
    _key_sensor("fingerprints", "fingerprint"),
    _key_sensor("access_keys", "card"),
    _key_sensor("pin_codes", "pin"),
)


DIRECTION = SensorEntityDescription(
    key="direction",
    translation_key="direction",
    device_class=SensorDeviceClass.ENUM,
    options=["in", "out", "nothing"],
)


ADDRESSES = tuple(
    SensorEntityDescription(
        key=key, translation_key=key, entity_category=EntityCategory.DIAGNOSTIC
    )
    for key in ("ip_address", "mac_address")
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: EasyKeyConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add the sensors."""
    coordinator = entry.runtime_data
    async_add_entities(
        [
            SignedInOnSensor(coordinator, "signed_in_on"),
            DeviceCountSensor(coordinator, "own_devices"),
            DeviceCountSensor(coordinator, "guest_devices"),
        ]
    )
    async_add_entities(
        EasyKeySensor(coordinator, device_id, description)
        for device_id in coordinator.data
        for description in DESCRIPTIONS
    )
    async_add_entities(
        DirectionSensor(coordinator, device_id, DIRECTION)
        for device_id in coordinator.data
    )
    # With more locks, nothing tells which address is of which lock.
    if len(coordinator.data) == 1 and "dhcp" in hass.config.components:
        # Read from disk here, so that the sensors do not block the event loop.
        await async_import_module(hass, f"{__package__}.network")
        async_add_entities(
            AddressSensor(coordinator, device_id, description)
            for device_id in coordinator.data
            for description in ADDRESSES
        )


class EasyKeySensor(EasyKeyEntity, SensorEntity):
    """A sensor of a lock."""

    entity_description: EasyKeySensorDescription
    _unrecorded_attributes = frozenset({"keys"})

    @property
    def native_value(self) -> str | int | datetime | None:
        """Return the state."""
        return self.entity_description.value(self.lock_data)

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        """Return who or what caused the activity."""
        attributes = self.entity_description.attributes
        return attributes(self.lock_data) if attributes else None


class DirectionSensor(EasyKeyEntity, SensorEntity):
    """In or out for a while after an unlock, and then nothing.

    Another unlock starts the time again.
    """

    _latest: Activity | None = None
    _handled: LockData | None = None
    _cancel: CALLBACK_TYPE | None = None

    @property
    def available(self) -> bool:
        """Also hide the state while the lock is offline."""
        return super().available and bool(self.lock_data.status.online)

    @property
    def native_value(self) -> str | None:
        """Return the direction."""
        return self._latest.direction if self._latest else "nothing"

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return who or what unlocked last."""
        latest = self._latest
        return {
            "user": latest.name if latest else None,
            "method": latest.method if latest else None,
            "key_number": latest.key_number if latest else None,
            "time": latest.time.isoformat() if latest and latest.time else None,
        }

    @callback
    def _handle_coordinator_update(self) -> None:
        data = self.lock_data
        # Listeners also run when only the session or the settings changed.
        if data is not self._handled:
            self._handled = data
            for activity in data.new_activities:
                if activity.direction:
                    self._latest = activity
                    self._start_timer()
        super()._handle_coordinator_update()

    @callback
    def _start_timer(self) -> None:
        self._stop_timer()
        # From now, not from the time in the log, which can be a poll ago.
        options = self.coordinator.config_entry.options
        timeouts = options.get(CONF_DIRECTION_TIMEOUTS, {})
        seconds = timeouts.get(self._device_id, DIRECTION_TIMEOUT)
        self._cancel = async_call_later(self.hass, seconds, self._time_out)

    @callback
    def _time_out(self, _now: datetime) -> None:
        self._cancel = None
        self._latest = None
        self.async_write_ha_state()

    @callback
    def _stop_timer(self) -> None:
        if self._cancel:
            self._cancel()
            self._cancel = None

    async def async_will_remove_from_hass(self) -> None:
        """Stop the timer."""
        self._stop_timer()
        await super().async_will_remove_from_hass()


class AddressSensor(EasyKeyEntity, SensorEntity):
    """The IP or MAC address of the only lock, as Home Assistant sees it."""

    @property
    def available(self) -> bool:
        """Stay available, as this does not come from the cloud."""
        return True

    @property
    def native_value(self) -> str | None:
        """Return the address."""
        # Loaded late: Home Assistant may run without its network discovery.
        from .network import find_lock

        if (lock := find_lock(self.hass)) is None:
            return None
        if self.entity_description.key == "ip_address":
            return lock.ip
        return format_mac(lock.macaddress)


class SignedInOnSensor(EasyKeyAccountEntity, SensorEntity):
    """Which device holds the only session EasyKey allows."""

    _attr_device_class = SensorDeviceClass.ENUM
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_options: ClassVar[list[str]] = ["home_assistant", "other_device"]

    @property
    def native_value(self) -> str:
        """Return the device."""
        paused = self.coordinator.paused_since is not None
        return "other_device" if paused else "home_assistant"


class DeviceCountSensor(EasyKeyAccountEntity, SensorEntity):
    """How many devices the account owns, or has shared with it."""

    _attr_entity_category = EntityCategory.DIAGNOSTIC

    @property
    def available(self) -> bool:
        """Hide an old count while signed out."""
        return self.coordinator.paused_since is None and self.native_value is not None

    @property
    def native_value(self) -> int | None:
        """Return the count."""
        return getattr(self.coordinator.client, self.translation_key)
