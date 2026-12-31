"""Limits for the lock alerts, and how long in or out is shown."""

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
from .const import (
    BATTERY_LEVEL,
    CONF_DIRECTION_TIMEOUTS,
    DIRECTION_TIMEOUT,
    UNLOCKED_MINUTES,
)
from .coordinator import EasyKeyConfigEntry
from .entity import EasyKeyAlertEntity, EasyKeyEntity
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

TIMEOUT = NumberEntityDescription(
    key="direction_timeout",
    translation_key="direction_timeout",
    entity_category=EntityCategory.CONFIG,
    device_class=NumberDeviceClass.DURATION,
    native_unit_of_measurement=UnitOfTime.SECONDS,
    native_min_value=10,
    native_max_value=3600,
    native_step=1,
    mode=NumberMode.BOX,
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
    async_add_entities(
        DirectionTimeout(coordinator, device_id, TIMEOUT)
        for device_id in coordinator.data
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


class DirectionTimeout(EasyKeyEntity, NumberEntity):
    """How long the sensor shows in or out."""

    @property
    def available(self) -> bool:
        """Stay available, as Home Assistant keeps this setting itself."""
        return True

    @property
    def native_value(self) -> float:
        """Return the time."""
        timeouts = self.coordinator.config_entry.options.get(
            CONF_DIRECTION_TIMEOUTS, {}
        )
        return timeouts.get(self._device_id, DIRECTION_TIMEOUT)

    async def async_set_native_value(self, value: float) -> None:
        """Change the time, from the next unlock on."""
        await require_manager(self)
        entry = self.coordinator.config_entry
        timeouts = {
            **entry.options.get(CONF_DIRECTION_TIMEOUTS, {}),
            self._device_id: int(value),
        }
        self.hass.config_entries.async_update_entry(
            entry, options={**entry.options, CONF_DIRECTION_TIMEOUTS: timeouts}
        )
