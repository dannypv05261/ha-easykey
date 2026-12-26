"""Hides what a lock model does not have."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er

from .api import LockDetails
from .const import CONF_ALERTS, DOMAIN, HA_ALERTS

# What the cloud says a model can do, and the entities that need it.
NEEDS = {
    "autolock": ("auto_lock", "alert_auto_lock_off"),
    "leavemode": ("defence_mode", "alert_away_mode_alarm"),
    "insidelock": ("inside_deadlock",),
    "safemode": ("security_mode",),
    "hijack": ("coercion_alert", "alert_duress"),
    "fingerprint": ("fingerprints",),
    "RFID": ("access_keys",),
    "voice": ("voice",),
    "language": ("language",),
}
# The cloud says nothing about these, so they wait for their first event.
WAITS = {
    "doorbell": ("alert_doorbell",),
    "vibration": ("alert_vibration", "alert_vibration_off"),
}
# Proof that a lock has something, whatever the cloud says.
PROOF = {
    "auto_lock_on": "autolock",
    "auto_lock_off": "autolock",
    "away_mode_on": "leavemode",
    "away_mode_off": "leavemode",
    "away_mode_alarm": "leavemode",
    "deadlock_on": "insidelock",
    "deadlock_off": "insidelock",
    "security_mode_on": "safemode",
    "security_mode_off": "safemode",
    "duress": "hijack",
    "doorbell": "doorbell",
    "vibration": "vibration",
    "vibration_on": "vibration",
    "vibration_off": "vibration",
}


def proven(events: Iterable[str]) -> set[str]:
    """Return what these events prove the lock to have."""
    return {PROOF[event] for event in events if event in PROOF}


def unsupported(details: LockDetails, seen: Iterable[str]) -> set[str] | None:
    """Return the keys of entities the lock has no use for, or None if unknown."""
    if not details.abilities:
        return None
    has = {name for name, able in details.abilities.items() if able} | set(seen)
    return {
        key
        for name, keys in {**NEEDS, **WAITS}.items()
        if name not in has
        for key in keys
    }


def alerts_on(entry: ConfigEntry, lock_id: str) -> bool:
    """Return whether the user turned the alerts of this lock on."""
    return entry.options.get(CONF_ALERTS, {}).get(lock_id, {}).get(HA_ALERTS, False)


@callback
def enable_alerts(
    hass: HomeAssistant, lock_id: str, enable: bool, hidden: set[str]
) -> None:
    """Enable the alert entities the lock has a use for, or disable them all."""
    registry = er.async_get(hass)
    prefix = f"{lock_id}_"
    for entry in list(registry.entities.values()):
        key = entry.unique_id.removeprefix(prefix)
        if entry.platform != DOMAIN or not key.startswith("alert_"):
            continue
        if not enable and entry.disabled_by is None:
            registry.async_update_entity(
                entry.entity_id, disabled_by=er.RegistryEntryDisabler.INTEGRATION
            )
        elif enable and entry.disabled_by is not None and key not in hidden:
            registry.async_update_entity(entry.entity_id, disabled_by=None)


@callback
def apply(
    hass: HomeAssistant, lock_id: str, old: set[str], new: set[str], alerts: bool
) -> None:
    """Disable and enable entities, leaving alone what the user chose.

    Only changes count, so an entity the user enabled anyway stays enabled.
    """
    registry = er.async_get(hass)
    ids: dict[str, Any] = {
        entry.unique_id: entry
        for entry in registry.entities.values()
        if entry.platform == DOMAIN
    }
    for key in old ^ new:
        if key.startswith("alert_") and not alerts:
            continue
        if not (entry := ids.get(f"{lock_id}_{key}")):
            continue
        if key in new and entry.disabled_by is None:
            registry.async_update_entity(
                entry.entity_id, disabled_by=er.RegistryEntryDisabler.INTEGRATION
            )
        elif key in old and entry.disabled_by is er.RegistryEntryDisabler.INTEGRATION:
            registry.async_update_entity(entry.entity_id, disabled_by=None)
