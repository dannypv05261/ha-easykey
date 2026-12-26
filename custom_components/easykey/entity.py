"""Base entity for EasyKey."""

from __future__ import annotations

from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.device_registry import (
    ChildDeviceInfo,
    DeviceEntryType,
    DeviceInfo,
)
from homeassistant.helpers.entity import EntityDescription
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .api import joined, software_version
from .const import DOMAIN
from .coordinator import EasyKeyCoordinator, LockData
from .support import alerts_on


def lock_device_info(data: LockData) -> DeviceInfo:
    """Describe the device of a lock."""
    info = DeviceInfo(
        identifiers={(DOMAIN, data.lock.device_id)},
        manufacturer="EasyKey",
        name=data.lock.name,
    )
    # Unknown while paused; None would erase what the registry already has.
    if data.details.model:
        info.model = data.details.model
    if version := software_version(data.details):
        info.sw_version = version
    if version := joined(data.details.hardware, data.details.wifi_hardware):
        info.hw_version = version
    return info


class EasyKeyEntity(CoordinatorEntity[EasyKeyCoordinator]):
    """An entity that belongs to one lock."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: EasyKeyCoordinator,
        device_id: str,
        description: EntityDescription,
    ) -> None:
        """Attach the entity to its lock."""
        super().__init__(coordinator)
        self.entity_description = description
        self._device_id = device_id
        self._attr_unique_id = f"{device_id}_{description.key}"
        self._attr_entity_registry_enabled_default = (
            description.key not in coordinator.hidden(device_id)
        )
        self._attr_device_info = lock_device_info(self.lock_data)

    @property
    def available(self) -> bool:
        """Hide old readings while another device holds the session."""
        return super().available and self.coordinator.paused_since is None

    @property
    def lock_data(self) -> LockData:
        """Return the latest data of this lock."""
        return self.coordinator.data[self._device_id]


class EasyKeyAlertEntity(EasyKeyEntity):
    """A setting for the alerts, which have a page of their own under the lock."""

    def __init__(
        self,
        coordinator: EasyKeyCoordinator,
        device_id: str,
        description: EntityDescription,
    ) -> None:
        """Attach the entity to the alerts of its lock."""
        super().__init__(coordinator, device_id, description)
        if not alerts_on(coordinator.config_entry, device_id):
            self._attr_entity_registry_enabled_default = False
        lock = dr.async_get(coordinator.hass).async_get_or_create_from_info(
            config_entry_id=coordinator.config_entry.entry_id,
            device_info=lock_device_info(self.lock_data),
        )
        self._attr_device_info = ChildDeviceInfo(
            identifiers={(DOMAIN, f"{device_id}_alerts")},
            translation_key="alerts",
            parent_device_id=lock.id,
        )

    @property
    def available(self) -> bool:
        """Stay available, as Home Assistant keeps this setting itself."""
        return True


class EasyKeyAccountEntity(CoordinatorEntity[EasyKeyCoordinator]):
    """An entity about the EasyKey session, usable even when the cloud is not."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: EasyKeyCoordinator, key: str) -> None:
        """Attach the entity to the account."""
        super().__init__(coordinator)
        entry_id = coordinator.config_entry.entry_id
        self._attr_translation_key = key
        self._attr_unique_id = f"{entry_id}_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry_id)},
            entry_type=DeviceEntryType.SERVICE,
            manufacturer="EasyKey",
            name="EasyKey account",
        )

    @property
    def available(self) -> bool:
        """Stay available, as this is how the user reconnects."""
        return True
