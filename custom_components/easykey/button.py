"""Button that frees the EasyKey account for the phone app."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import EasyKeyConfigEntry
from .entity import EasyKeyAccountEntity
from .permissions import require_manager

PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant,
    entry: EasyKeyConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add the button."""
    async_add_entities([SignOutButton(entry.runtime_data, "sign_out")])


class SignOutButton(EasyKeyAccountEntity, ButtonEntity):
    """Signs Home Assistant out of EasyKey."""

    _attr_entity_category = EntityCategory.CONFIG

    async def async_press(self) -> None:
        """Sign out until the password is entered again."""
        await require_manager(self)
        await self.coordinator.async_sign_out()
