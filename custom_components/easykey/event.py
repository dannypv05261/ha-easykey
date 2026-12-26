"""Lock activity as events, for automations."""

from __future__ import annotations

from typing import ClassVar

from homeassistant.components.event import EventEntity, EventEntityDescription
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import EVENTS, OTHER_EVENT
from .coordinator import EasyKeyConfigEntry, LockData
from .entity import EasyKeyEntity

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: EasyKeyConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add an event entity for each lock."""
    description = EventEntityDescription(key="activity", translation_key="activity")
    async_add_entities(
        ActivityEvent(entry.runtime_data, device_id, description)
        for device_id in entry.runtime_data.data
    )


class ActivityEvent(EasyKeyEntity, EventEntity):
    """Fires once for each new entry of the activity log."""

    _attr_event_types: ClassVar[list[str]] = [
        *dict.fromkeys(EVENTS.values()),
        OTHER_EVENT,
    ]
    _handled: LockData | None = None

    @callback
    def _handle_coordinator_update(self) -> None:
        data = self.lock_data
        # Listeners also run when only the session changed.
        if data is not self._handled:
            self._handled = data
            for activity in data.new_activities:
                self._trigger_event(
                    activity.event,
                    {
                        "method": activity.method,
                        "user": activity.name,
                        "key_type": activity.key_type,
                        "key_number": activity.key_number,
                        "time": activity.time.isoformat() if activity.time else None,
                    },
                )
                self.async_write_ha_state()
        super()._handle_coordinator_update()
