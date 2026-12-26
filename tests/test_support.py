"""Entities a lock model has no use for."""

import pytest
from homeassistant.helpers import entity_registry as er

from custom_components.easykey.alerts import lock_options
from custom_components.easykey.const import ALERTS, DOMAIN
from custom_components.easykey.support import NEEDS

from .test_features import log
from .test_integration import poll, setup

ALL = {name: {"enable": 1} for name in NEEDS}


def disabled(hass):
    return {
        entry.unique_id.removeprefix("TESTLOCK0001_")
        for entry in er.async_get(hass).entities.values()
        if entry.platform == DOMAIN and entry.disabled_by
    }


def entity(hass, domain, key):
    registry = er.async_get(hass)
    entity_id = registry.async_get_entity_id(domain, DOMAIN, f"TESTLOCK0001_{key}")
    return registry.async_get(entity_id)


async def alerts_switch(hass, on):
    await hass.services.async_call(
        "switch",
        "turn_on" if on else "turn_off",
        {"entity_id": entity(hass, "switch", "ha_alerts").entity_id},
        blocking=True,
    )
    await hass.async_block_till_done(wait_background_tasks=True)


async def test_unknown_abilities_hide_nothing(hass, patched_cloud):
    await setup(hass)
    await alerts_switch(hass, True)
    assert disabled(hass) == set()


@pytest.mark.parametrize("name", NEEDS)
async def test_new_lock(hass, patched_cloud, name):
    patched_cloud.ability = {**ALL, name: {"enable": 0}}
    await setup(hass)
    await alerts_switch(hass, True)
    waiting = {"alert_doorbell", "alert_vibration", "alert_vibration_off"}
    assert disabled(hass) == waiting | set(NEEDS[name])


async def test_upgrade_then_first_ring(hass, patched_cloud):
    entry = await setup(hass)
    await alerts_switch(hass, True)
    assert disabled(hass) == set()
    patched_cloud.ability = ALL
    entry.runtime_data._details_due.clear()
    await poll(hass)
    assert "alert_doorbell" in disabled(hass)
    assert hass.states.get(entity(hass, "switch", "alert_tamper").entity_id)

    # The user may enable one anyway, or disable one that works.
    registry = er.async_get(hass)
    registry.async_update_entity(
        entity(hass, "switch", "alert_vibration").entity_id, disabled_by=None
    )
    registry.async_update_entity(
        entity(hass, "switch", "alert_tamper").entity_id,
        disabled_by=er.RegistryEntryDisabler.USER,
    )
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    await poll(hass)
    assert disabled(hass) == {"alert_doorbell", "alert_vibration_off", "alert_tamper"}

    patched_cloud.logs.insert(0, log(23))
    await poll(hass)
    assert disabled(hass) == {"alert_vibration_off", "alert_tamper"}

    # Remembered when the ring has left the log.
    del patched_cloud.logs[0]
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    await poll(hass)
    assert "alert_doorbell" not in disabled(hass)
    assert hass.states.get(entity(hass, "switch", "alert_doorbell").entity_id)


async def test_all_alerts_ignores_hidden_ones(hass, patched_cloud):
    patched_cloud.ability = ALL
    await setup(hass)
    await alerts_switch(hass, True)
    all_alerts = entity(hass, "switch", "alert_all").entity_id
    for entry in list(er.async_get(hass).entities.values()):
        state = hass.states.get(entry.entity_id)
        if "_alert_" in entry.unique_id and state and state.state == "off":
            if entry.entity_id == all_alerts:
                continue
            await hass.services.async_call(
                "switch", "turn_on", {"entity_id": entry.entity_id}, blocking=True
            )
    await hass.async_block_till_done()
    assert hass.states.get(all_alerts).state == "on"


async def test_an_event_outweighs_the_cloud(hass, patched_cloud):
    patched_cloud.ability = {**ALL, "leavemode": {"enable": 0}}
    patched_cloud.logs.insert(0, log(9))
    await setup(hass)
    assert "defence_mode" not in disabled(hass)


def alert_states(hass):
    return {
        entry.unique_id.removeprefix("TESTLOCK0001_alert_"): (
            entry.disabled_by or hass.states.get(entry.entity_id).state
        )
        for entry in er.async_get(hass).entities.values()
        if "_alert_" in entry.unique_id
    }


async def test_alerts_switch_on_the_lock_page(hass, patched_cloud):
    patched_cloud.ability = ALL
    entry = await setup(hass)
    main = entity(hass, "switch", "ha_alerts")
    assert main.device_id == entity(hass, "sensor", "last_activity").device_id
    assert main.entity_category == "config"
    assert hass.states.get(main.entity_id).state == "off"
    assert set(alert_states(hass).values()) == {"integration"}
    assert set(ALERTS) < set(alert_states(hass))

    # Proof of a doorbell changes nothing while the alerts are off.
    patched_cloud.logs.insert(0, log(23))
    await poll(hass)
    assert set(alert_states(hass).values()) == {"integration"}

    await alerts_switch(hass, True)
    states = alert_states(hass)
    assert {key for key, state in states.items() if state == "integration"} == {
        "vibration",
        "vibration_off",
    }
    assert {states[key] for key in ALERTS if not key.startswith("vibration")} == {"on"}

    # A restart keeps it, and what the user turned off.
    tamper = entity(hass, "switch", "alert_tamper").entity_id
    await hass.services.async_call(
        "switch", "turn_off", {"entity_id": tamper}, blocking=True
    )
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert hass.states.get(main.entity_id).state == "on"
    assert alert_states(hass) == {**states, "tamper": "off", "all": "off"}

    await alerts_switch(hass, False)
    assert set(alert_states(hass).values()) == {"integration"}
    assert hass.states.get(main.entity_id).state == "off"


async def test_update_disables_alerts_made_before_the_switch(hass, patched_cloud):
    entry = await setup(hass)
    tamper = entity(hass, "switch", "alert_tamper").entity_id
    er.async_get(hass).async_update_entity(tamper, disabled_by=None)
    hass.config_entries.async_update_entry(
        entry, options={"alerts": {"TESTLOCK0001": {"tamper": True}}}
    )
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert set(alert_states(hass).values()) == {"integration"}
    assert not lock_options(entry, "TESTLOCK0001")["tamper"]
