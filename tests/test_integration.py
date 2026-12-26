"""Behaviour inside Home Assistant."""

import json
from datetime import timedelta

import pytest
from homeassistant.config_entries import SOURCE_REAUTH, SOURCE_USER, ConfigEntryState
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
    flush_store,
)

from custom_components.easykey import api
from custom_components.easykey.const import DOMAIN
from custom_components.easykey.coordinator import session_store
from custom_components.easykey.diagnostics import (
    async_get_config_entry_diagnostics,
)

from .conftest import EMAIL, LOCK_ID, PASSWORD

USER_INPUT = {"username": EMAIL, "password": PASSWORD, "country": "SG"}


async def setup(hass):
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}, data=USER_INPUT
    )
    await hass.async_block_till_done()
    return result["result"]


async def poll(hass):
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=61))
    await hass.async_block_till_done(wait_background_tasks=True)


async def test_entities_follow_the_lock(hass, patched_cloud):
    entry = await setup(hass)
    assert entry.state is ConfigEntryState.LOADED
    assert hass.states.get("binary_sensor.front_door_lock").state == "off"
    assert hass.states.get("binary_sensor.front_door_connectivity").state == "on"
    assert hass.states.get("sensor.front_door_battery").state == "80"
    activity = hass.states.get("sensor.front_door_last_activity")
    assert activity.state == "unlocked"
    assert activity.attributes["method"] == "fingerprint"
    assert (
        hass.states.get("sensor.front_door_last_activity_time").state
        == "2025-12-24T16:00:00+00:00"
    )
    assert not hass.states.async_entity_ids("lock")

    patched_cloud.status["lockStatus"] = 1
    await poll(hass)
    assert hass.states.get("binary_sensor.front_door_lock").state == "on"

    patched_cloud.fail["/v2/devstatus"] = (502, b"")
    await poll(hass)
    assert hass.states.get("binary_sensor.front_door_lock").state == "unavailable"
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_detail_failure_keeps_lock_state(hass, patched_cloud):
    patched_cloud.fail["/v3/dev/detail"] = (502, b"")
    await setup(hass)
    assert hass.states.get("binary_sensor.front_door_lock").state == "off"
    assert hass.states.get("sensor.front_door_battery").state == "unknown"


async def test_diagnostics_and_logs_hold_no_secrets(hass, patched_cloud, caplog):
    entry = await setup(hass)
    # The test toolkit's fake storage logs what it saves; the real one does not.
    logs = [
        record.getMessage()
        for record in caplog.records
        if record.name != "pytest_homeassistant_custom_component.common"
    ]
    text = json.dumps([await async_get_config_entry_diagnostics(hass, entry), logs])
    for secret in (EMAIL, PASSWORD, LOCK_ID, "secret-one", "access-1", "sign-1"):
        assert secret not in text


async def test_password_is_not_saved(hass, patched_cloud, hass_storage):
    entry = await setup(hass)
    await flush_store(hass.config_entries._store)
    assert set(entry.data) == {"username", "country", "agent_token"}
    assert "access-1" in json.dumps(hass_storage[f"{DOMAIN}.{entry.entry_id}"])
    assert PASSWORD not in json.dumps(hass_storage)


async def test_update_forgets_the_password_but_stays_signed_in(
    hass, patched_cloud, hass_storage
):
    client = api.EasyKeyClient(patched_cloud, EMAIL, "agent", "SG")
    await client.sign_in(PASSWORD)
    old = MockConfigEntry(
        domain=DOMAIN,
        version=1,
        unique_id=EMAIL,
        data={**USER_INPUT, "agent_token": "agent"},
        options={"stay_signed_in": False},
    )
    old.add_to_hass(hass)
    saved = {"session": client.session, "paused_since": None, "locks": []}
    await session_store(hass, old.entry_id).async_save(saved)
    registry = er.async_get(hass)
    switch = registry.async_get_or_create(
        "switch", DOMAIN, f"{old.entry_id}_stay_signed_in", config_entry=old
    )
    assert await hass.config_entries.async_setup(old.entry_id)
    await hass.async_block_till_done()
    await flush_store(hass.config_entries._store)
    assert hass.states.get("binary_sensor.front_door_lock").state == "off"
    assert [c[1] for c in patched_cloud.calls].count("/v1/signin") == 1
    assert PASSWORD not in json.dumps(hass_storage)
    assert old.options == {}
    assert registry.async_get(switch.entity_id) is None


async def test_missing_session_asks_for_the_password(hass, patched_cloud):
    entry = await setup(hass)
    await hass.config_entries.async_unload(entry.entry_id)
    await session_store(hass, entry.entry_id).async_remove()
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.SETUP_ERROR
    (flow,) = hass.config_entries.flow.async_progress()
    assert flow["context"]["source"] == SOURCE_REAUTH


async def test_setup_screen(hass, patched_cloud):
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {**USER_INPUT, "password": "bad"}
    )
    assert result["errors"] == {"base": "invalid_auth"}
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], USER_INPUT
    )
    await hass.async_block_till_done()
    assert result["type"] is FlowResultType.CREATE_ENTRY


async def test_setup_recovers_from_an_outage(hass, patched_cloud):
    patched_cloud.fail["/v3/device-list"] = (502, b"")
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}, data=USER_INPUT
    )
    assert result["errors"] == {"base": "cannot_connect"}
    patched_cloud.fail.clear()
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], USER_INPUT
    )
    await hass.async_block_till_done()
    assert result["type"] is FlowResultType.CREATE_ENTRY


@pytest.mark.parametrize(
    ("attribute", "value", "error"),
    [("exists", 0, "account_not_found"), ("device_type", 7, "no_locks")],
)
async def test_setup_errors(hass, patched_cloud, attribute, value, error):
    setattr(patched_cloud, attribute, value)
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}, data=USER_INPUT
    )
    assert result["errors"] == {"base": error}


async def test_email_is_not_the_title(hass, patched_cloud):
    entry = await setup(hass)
    assert entry.title == "EasyKey"
    for old, new in ((EMAIL, "EasyKey"), ("My door", "My door")):
        hass.config_entries.async_update_entry(entry, title=old)
        await hass.config_entries.async_reload(entry.entry_id)
        await hass.async_block_till_done()
        assert entry.title == new


async def test_no_lock_gives_the_session_back(hass, patched_cloud):
    patched_cloud.device_type = 1
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}, data=USER_INPUT
    )
    assert result["errors"] == {"base": "no_locks"}
    assert [c[1] for c in patched_cloud.calls].count("/v3/signout") == 1
