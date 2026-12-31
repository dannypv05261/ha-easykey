"""Settings kept by the EasyKey cloud, and switches for the alerts."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from homeassistant.components.switch import SwitchEntity, SwitchEntityDescription
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .alerts import lock_options, set_lock_options
from .api import LockDetails
from .const import (
    ALARMS_RING,
    ALERTS,
    CAME_IN_IGNORED,
    CONF_PHONES,
    DOMAIN,
    HA_ALERTS,
    QUIET_HOURS,
)
from .coordinator import EasyKeyConfigEntry
from .entity import (
    EasyKeyAccountEntity,
    EasyKeyAlertEntity,
    EasyKeyEntity,
)
from .permissions import require_manager
from .support import alerts_on, enable_alerts

PARALLEL_UPDATES = 1


@dataclass(frozen=True, kw_only=True)
class LockOptionDescription(SwitchEntityDescription):
    """Describes a setting that the cloud keeps for a lock."""

    option: str
    value: Callable[[LockDetails], bool | None]


# Without a category, the page shows these under "Controls", above the others.
CONTROLS = {"all", QUIET_HOURS, ALARMS_RING}

DESCRIPTIONS = (
    LockOptionDescription(
        key="push_notifications",
        translation_key="push_notifications",
        entity_category=EntityCategory.CONFIG,
        option="pushenable",
        value=lambda details: details.push_notifications,
    ),
    LockOptionDescription(
        key="coercion_alert",
        translation_key="coercion_alert",
        entity_category=EntityCategory.CONFIG,
        option="hijack",
        value=lambda details: details.coercion_alert,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: EasyKeyConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add the switches."""
    coordinator = entry.runtime_data
    async_add_entities(
        [AccountNotificationsSwitch(coordinator, "account_notifications")]
    )
    async_add_entities(
        LockOptionSwitch(coordinator, device_id, description)
        for device_id in coordinator.data
        for description in DESCRIPTIONS
    )
    async_add_entities(
        AlertsSwitch(
            coordinator,
            device_id,
            SwitchEntityDescription(
                key=HA_ALERTS,
                translation_key=HA_ALERTS,
                entity_category=EntityCategory.CONFIG,
            ),
        )
        for device_id in coordinator.data
    )
    # Replaced by one switch for coming in and one for going out.
    registry = er.async_get(hass)
    for device_id in coordinator.data:
        if old := registry.async_get_entity_id(
            "switch", DOMAIN, f"{device_id}_alert_unlocked"
        ):
            registry.async_remove(old)
    async_add_entities(
        AlertSwitch(
            coordinator,
            device_id,
            SwitchEntityDescription(
                key=f"alert_{alert}",
                translation_key=f"alert_{alert}",
                entity_category=None if alert in CONTROLS else EntityCategory.CONFIG,
            ),
        )
        for device_id in coordinator.data
        for alert in ("all", *ALERTS, QUIET_HOURS, ALARMS_RING)
    )


class LockOptionSwitch(EasyKeyEntity, SwitchEntity):
    """A cloud setting of a lock."""

    entity_description: LockOptionDescription

    @property
    def is_on(self) -> bool | None:
        """Return the setting."""
        return self.entity_description.value(self.lock_data.details)

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Turn the setting on."""
        await require_manager(self)
        await self._set(True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Turn the setting off."""
        await require_manager(self)
        await self._set(False)

    async def _set(self, enabled: bool) -> None:
        client = self.coordinator.client
        await self.coordinator.async_command(
            self._device_id,
            lambda lock, details: client.set_option(
                lock, details, self.entity_description.option, enabled
            ),
        )


class AccountNotificationsSwitch(EasyKeyAccountEntity, SwitchEntity):
    """The app's own notification switch, for every lock and phone at once."""

    _attr_entity_category = EntityCategory.CONFIG

    @property
    def available(self) -> bool:
        """Follow the session, unlike the way to reconnect."""
        coordinator = self.coordinator
        return coordinator.last_update_success and coordinator.paused_since is None

    @property
    def is_on(self) -> bool | None:
        """Return the setting as of the last sign-in, renewal or change here."""
        return self.coordinator.client.account_notifications

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Turn the app's notifications on."""
        await require_manager(self)
        await self._set(True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Turn the app's notifications off."""
        await require_manager(self)
        await self._set(False)

    async def _set(self, enabled: bool) -> None:
        client = self.coordinator.client
        await self.coordinator.async_command(
            next(iter(self.coordinator.data)),
            lambda lock, details: client.set_account_notifications(enabled),
            refresh=False,
        )
        self.async_write_ha_state()


class AlertsSwitch(EasyKeyEntity, SwitchEntity):
    """Brings the alerts and their entities to life, from the page of the lock."""

    @property
    def available(self) -> bool:
        """Stay available, as Home Assistant keeps this setting itself."""
        return True

    @property
    def is_on(self) -> bool:
        """Return whether the alerts are in use."""
        return alerts_on(self.coordinator.config_entry, self._device_id)

    @property
    def extra_state_attributes(self) -> dict[str, int]:
        """Tell the card whether any phone was chosen."""
        return {
            "phones": len(self.coordinator.config_entry.options.get(CONF_PHONES, []))
        }

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Enable every alert the lock supports, and turn it on."""
        await require_manager(self)
        if self.is_on:
            return
        self._set(True)
        # Home Assistant would only add the enabled entities after 30 seconds.
        self.hass.config_entries.async_schedule_reload(
            self.coordinator.config_entry.entry_id
        )

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Turn every alert off, and disable its entities."""
        await require_manager(self)
        self._set(False)

    def _set(self, enabled: bool) -> None:
        # An alert the lock does not seem to support is turned on too, so that it
        # works from the first time the lock proves otherwise.
        changes = {HA_ALERTS: enabled, **dict.fromkeys(ALERTS, enabled)}
        entry = self.coordinator.config_entry
        set_lock_options(self.hass, entry, self._device_id, changes)
        hidden = self.coordinator.hidden(self._device_id)
        enable_alerts(self.hass, self._device_id, enabled, hidden)


class AlertSwitch(EasyKeyAlertEntity, SwitchEntity):
    """Whether Home Assistant notifies the chosen phones about something."""

    @property
    def _alerts(self) -> tuple[str, ...]:
        alert = self.entity_description.key.removeprefix("alert_")
        return ALERTS if alert == "all" else (alert,)

    @property
    def is_on(self) -> bool:
        """Return whether the alert is wanted, or every one of them."""
        entry = self.coordinator.config_entry
        options = lock_options(entry, self._device_id)
        # An alert the lock cannot give must not keep "All alerts" off.
        hidden = self.coordinator.hidden(self._device_id)
        return all(
            options[alert]
            for alert in self._alerts
            if len(self._alerts) == 1 or f"alert_{alert}" not in hidden
        )

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Tell the card whether any phone was chosen, and who is left out."""
        entry = self.coordinator.config_entry
        attributes: dict[str, Any] = {"phones": len(entry.options.get(CONF_PHONES, []))}
        if self.entity_description.key == "alert_came_in":
            options = lock_options(entry, self._device_id)
            attributes["ignored_keys"] = options[CAME_IN_IGNORED]
        return attributes

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Turn the alert on."""
        await require_manager(self)
        self._set(True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Turn the alert off."""
        await require_manager(self)
        self._set(False)

    def _set(self, enabled: bool) -> None:
        entry = self.coordinator.config_entry
        changes = dict.fromkeys(self._alerts, enabled)
        set_lock_options(self.hass, entry, self._device_id, changes)
