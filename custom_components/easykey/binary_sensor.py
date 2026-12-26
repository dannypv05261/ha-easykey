"""Lock state, connection and modes for EasyKey."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import EasyKeyConfigEntry, LockData
from .entity import EasyKeyEntity

PARALLEL_UPDATES = 0


@dataclass(frozen=True, kw_only=True)
class EasyKeyBinarySensorDescription(BinarySensorEntityDescription):
    """Describes a binary sensor."""

    value: Callable[[LockData], bool | None]


DESCRIPTIONS = (
    EasyKeyBinarySensorDescription(
        key="lock",
        translation_key="lock",
        device_class=BinarySensorDeviceClass.LOCK,
        value=lambda data: data.status.unlocked,
    ),
    EasyKeyBinarySensorDescription(
        key="online",
        device_class=BinarySensorDeviceClass.CONNECTIVITY,
        entity_category=EntityCategory.DIAGNOSTIC,
        value=lambda data: data.status.online,
    ),
    EasyKeyBinarySensorDescription(
        key="defence_mode",
        translation_key="defence_mode",
        value=lambda data: data.details.defence_mode,
    ),
    EasyKeyBinarySensorDescription(
        key="auto_lock",
        translation_key="auto_lock",
        value=lambda data: data.details.auto_lock,
    ),
    EasyKeyBinarySensorDescription(
        key="inside_deadlock",
        translation_key="inside_deadlock",
        value=lambda data: data.details.inside_deadlock,
    ),
    EasyKeyBinarySensorDescription(
        key="security_mode",
        translation_key="security_mode",
        value=lambda data: data.details.security_mode,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: EasyKeyConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add the binary sensors."""
    async_add_entities(
        EasyKeyBinarySensor(entry.runtime_data, device_id, description)
        for device_id in entry.runtime_data.data
        for description in DESCRIPTIONS
    )


class EasyKeyBinarySensor(EasyKeyEntity, BinarySensorEntity):
    """A binary sensor of a lock."""

    entity_description: EasyKeyBinarySensorDescription

    @property
    def is_on(self) -> bool | None:
        """Return the state; for the lock, on means unlocked."""
        return self.entity_description.value(self.lock_data)
