"""Limits for the lock alerts."""

from __future__ import annotations

from homeassistant.components.number import (
    NumberDeviceClass,
    NumberEntity,
    NumberEntityDescription,
    NumberMode,
)
from homeassistant.const import PERCENTAGE, EntityCategory, UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .alerts import lock_options, set_lock_options
from .const import BATTERY_LEVEL, UNLOCKED_MINUTES
from .coordinator import EasyKeyConfigEntry
from .entity import EasyKeyAlertEntity
from .permissions import require_manager

PARALLEL_UPDATES = 0

DESCRIPTIONS = (
    NumberEntityDescription(
        key=UNLOCKED_MINUTES,
        translation_key=UNLOCKED_MINUTES,
        entity_category=EntityCategory.CONFIG,
        device_class=NumberDeviceClass.DURATION,
        native_unit_of_measurement=UnitOfTime.MINUTES,
        native_min_value=1,
        native_max_value=1440,
        native_step=1,
        mode=NumberMode.BOX,
    ),
    NumberEntityDescription(
        key=BATTERY_LEVEL,
        translation_key=BATTERY_LEVEL,
        entity_category=EntityCategory.CONFIG,
        native_unit_of_measurement=PERCENTAGE,
        native_min_value=5,
        native_max_value=95,
        native_step=5,
        mode=NumberMode.BOX,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: EasyKeyConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add the limits."""
    coordinator = entry.runtime_data
    async_add_entities(
        AlertLimit(coordinator, device_id, description)
        for device_id in coordinator.data
        for description in DESCRIPTIONS
    )


class AlertLimit(EasyKeyAlertEntity, NumberEntity):
    """When an alert is sent."""

    @property
    def native_value(self) -> float:
        """Return the limit."""
        entry = self.coordinator.config_entry
        return lock_options(entry, self._device_id)[self.entity_description.key]

    async def async_set_native_value(self, value: float) -> None:
        """Change the limit."""
        await require_manager(self)
        entry, key = self.coordinator.config_entry, self.entity_description.key
        set_lock_options(self.hass, entry, self._device_id, {key: int(value)})
