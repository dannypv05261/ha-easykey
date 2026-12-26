"""Firmware updates for EasyKey."""

from __future__ import annotations

import time
from typing import Any

from homeassistant.components.update import (
    UpdateDeviceClass,
    UpdateEntity,
    UpdateEntityDescription,
    UpdateEntityFeature,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .api import joined, software_version
from .const import DOMAIN, INSTALL_MIN_BATTERY, INSTALL_TIMEOUT
from .coordinator import EasyKeyConfigEntry, EasyKeyCoordinator
from .entity import EasyKeyEntity
from .permissions import require_manager

PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant,
    entry: EasyKeyConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add the update of each lock the account owns."""
    coordinator = entry.runtime_data
    async_add_entities(
        FirmwareUpdate(coordinator, device_id)
        for device_id, data in coordinator.data.items()
        if not data.lock.shared
    )


class FirmwareUpdate(EasyKeyEntity, UpdateEntity):
    """Firmware of the lock and its Wi-Fi part, which the app updates together."""

    _attr_supported_features = (
        UpdateEntityFeature.INSTALL | UpdateEntityFeature.PROGRESS
    )
    _attr_release_summary = (
        "Stay at home with the door open and a mechanical key at hand. "
        "Do not remove the batteries while the lock updates."
    )

    def __init__(self, coordinator: EasyKeyCoordinator, device_id: str) -> None:
        """Set up the entity."""
        super().__init__(
            coordinator,
            device_id,
            UpdateEntityDescription(
                key="firmware",
                translation_key="firmware",
                device_class=UpdateDeviceClass.FIRMWARE,
            ),
        )
        self._install_until: float | None = None

    @property
    def installed_version(self) -> str | None:
        """Return the installed versions."""
        return software_version(self.lock_data.details)

    @property
    def latest_version(self) -> str | None:
        """Return the newest versions."""
        firmware = self.lock_data.firmware
        return joined(firmware.lock, firmware.wifi) if firmware else None

    @property
    def release_url(self) -> str | None:
        """Return the release notes."""
        url = self.lock_data.firmware and self.lock_data.firmware.notes_url
        return url if url and url.startswith("https://") else None

    @property
    def in_progress(self) -> bool:
        """Return whether the lock was asked to update and has not yet done so."""
        return self._install_until is not None

    def version_is_newer(self, latest_version: str, installed_version: str) -> bool:
        """Trust the client, which has compared both parts."""
        return latest_version != installed_version

    @callback
    def _handle_coordinator_update(self) -> None:
        if self._install_until is not None and (
            self.installed_version == self.latest_version
            or time.monotonic() >= self._install_until
        ):
            self._install_until = None
        registry = dr.async_get(self.hass)
        device = registry.async_get_device_by_identifier(
            (DOMAIN, self._device_id), self.coordinator.config_entry.entry_id
        )
        version = self.installed_version
        if device and version and device.sw_version != version:
            registry.async_update_device(device.id, sw_version=version)
        super()._handle_coordinator_update()

    async def async_install(
        self, version: str | None, backup: bool, **kwargs: Any
    ) -> None:
        """Ask the lock to update."""
        await require_manager(self)
        data = self.lock_data
        firmware, battery = data.firmware, data.details.battery
        if firmware is None or not data.status.online:
            raise HomeAssistantError(
                translation_domain=DOMAIN, translation_key="lock_offline"
            )
        if battery is None or battery < INSTALL_MIN_BATTERY:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="battery_low",
                translation_placeholders={"minimum": str(INSTALL_MIN_BATTERY)},
            )
        client = self.coordinator.client
        await self.coordinator.async_command(
            self._device_id,
            lambda lock, details: client.install_firmware(lock, details, firmware),
            refresh=False,
        )
        self._install_until = time.monotonic() + INSTALL_TIMEOUT.total_seconds()
