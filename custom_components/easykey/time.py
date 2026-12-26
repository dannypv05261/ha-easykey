"""When the alerts are silent."""

from __future__ import annotations

from datetime import time

from homeassistant.components.time import TimeEntity, TimeEntityDescription
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .alerts import lock_options, set_lock_options
from .const import QUIET_END, QUIET_START
from .coordinator import EasyKeyConfigEntry
from .entity import EasyKeyAlertEntity
from .permissions import require_manager

PARALLEL_UPDATES = 0

DESCRIPTIONS = tuple(
    TimeEntityDescription(key=key, translation_key=key)
    for key in (QUIET_START, QUIET_END)
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: EasyKeyConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add the start and end of the quiet hours."""
    coordinator = entry.runtime_data
    async_add_entities(
        QuietTime(coordinator, device_id, description)
        for device_id in coordinator.data
        for description in DESCRIPTIONS
    )


class QuietTime(EasyKeyAlertEntity, TimeEntity):
    """The start or end of the quiet hours, in Home Assistant's time zone."""

    @property
    def native_value(self) -> time:
        """Return the time."""
        options = lock_options(self.coordinator.config_entry, self._device_id)
        return time.fromisoformat(options[self.entity_description.key])

    async def async_set_value(self, value: time) -> None:
        """Change the time."""
        await require_manager(self)
        entry, key = self.coordinator.config_entry, self.entity_description.key
        set_lock_options(self.hass, entry, self._device_id, {key: value.isoformat()})
