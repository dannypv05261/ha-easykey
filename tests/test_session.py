"""Sharing the single EasyKey session with the phone app."""

import asyncio

import pytest

from custom_components.easykey.coordinator import session_store

from .conftest import PASSWORD
from .test_integration import poll, setup

LOCK = "binary_sensor.front_door_lock"
HOLDER = "sensor.easykey_account_signed_in_on"


def sign_ins(cloud):
    return [c[1] for c in cloud.calls].count("/v1/signin")


async def phone_signs_in(hass, cloud):
    cloud.token_number += 1
    await poll(hass)
    assert hass.states.get(LOCK).state == "unavailable"
    assert hass.states.get(HOLDER).state == "other_device"


async def enter_password(hass, password=PASSWORD):
    (flow,) = hass.config_entries.flow.async_progress()
    result = await hass.config_entries.flow.async_configure(
        flow["flow_id"], {"password": password}
    )
    await hass.async_block_till_done()
    return result


async def press_sign_out(hass):
    await hass.services.async_call(
        "button",
        "press",
        {"entity_id": "button.easykey_account_sign_out_home_assistant"},
        blocking=True,
    )
    await hass.async_block_till_done()


async def test_phone_keeps_the_session_until_the_password_is_entered(
    hass, patched_cloud, caplog
):
    entry = await setup(hass)
    assert hass.states.get(HOLDER).state == "home_assistant"
    await phone_signs_in(hass, patched_cloud)
    calls = len(patched_cloud.calls)
    await poll(hass)
    await poll(hass)
    assert len(patched_cloud.calls) == calls

    # A restart keeps waiting, and still offers the password form.
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert len(patched_cloud.calls) == calls
    assert hass.states.get(LOCK).state == "unavailable"

    assert (await enter_password(hass, "wrong"))["errors"] == {"base": "invalid_auth"}
    assert hass.states.get(LOCK).state == "unavailable"
    assert (await enter_password(hass))["reason"] == "reauth_successful"
    assert hass.states.get(LOCK).state == "off"
    assert hass.states.get(HOLDER).state == "home_assistant"
    assert "session" not in entry.data
    assert not hass.config_entries.flow.async_progress()
    assert "update listener" not in caplog.text


async def test_restart_keeps_the_session(hass, patched_cloud):
    entry = await setup(hass)
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert hass.states.get(LOCK).state == "off"
    assert sign_ins(patched_cloud) == 1


async def test_renewed_session_survives_a_restart(hass, patched_cloud):
    entry = await setup(hass)
    entry.runtime_data.client._refresh_at = 0
    await poll(hass)
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert hass.states.get(LOCK).state == "off"
    assert sign_ins(patched_cloud) == 1


async def test_phone_signing_in_during_a_restart_is_noticed(hass, patched_cloud):
    entry = await setup(hass)
    assert await hass.config_entries.async_unload(entry.entry_id)
    patched_cloud.token_number += 1
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert sign_ins(patched_cloud) == 1
    assert hass.states.get(HOLDER).state == "other_device"
    assert len(hass.config_entries.flow.async_progress()) == 1


async def test_outage_does_not_ask_for_the_password(hass, patched_cloud):
    await setup(hass)
    patched_cloud.fail["/v2/devstatus"] = (502, b"")
    await poll(hass)
    assert not hass.config_entries.flow.async_progress()
    patched_cloud.fail.clear()
    await poll(hass)
    assert hass.states.get(LOCK).state == "off"


async def test_removal_deletes_the_saved_session(hass, patched_cloud):
    entry = await setup(hass)
    assert await session_store(hass, entry.entry_id).async_load()
    await hass.config_entries.async_remove(entry.entry_id)
    assert await session_store(hass, entry.entry_id).async_load() is None
    assert [c[1] for c in patched_cloud.calls].count("/v3/signout") == 1


async def test_removal_works_without_the_cloud(hass, patched_cloud):
    entry = await setup(hass)
    patched_cloud.fail["/v3/signout"] = (502, b"")
    await hass.config_entries.async_remove(entry.entry_id)
    assert await session_store(hass, entry.entry_id).async_load() is None


async def test_removal_after_a_sign_out_does_not_sign_out_again(hass, patched_cloud):
    entry = await setup(hass)
    await press_sign_out(hass)
    await hass.config_entries.async_remove(entry.entry_id)
    assert [c[1] for c in patched_cloud.calls].count("/v3/signout") == 1


@pytest.mark.parametrize("cloud_fails", [False, True])
async def test_sign_out_button(hass, patched_cloud, cloud_fails):
    await setup(hass)
    if cloud_fails:
        patched_cloud.fail["/v3/signout"] = (502, b"")
    await press_sign_out(hass)
    assert [c[1] for c in patched_cloud.calls].count("/v3/signout") == 1
    assert hass.states.get(LOCK).state == "unavailable"
    await poll(hass)
    assert sign_ins(patched_cloud) == 1
    await enter_password(hass)
    assert hass.states.get(LOCK).state == "off"


async def test_poll_during_sign_out_does_not_sign_in(hass, patched_cloud):
    entry = await setup(hass)
    coordinator = entry.runtime_data
    await asyncio.gather(
        coordinator.async_refresh(),
        coordinator.async_sign_out(),
        coordinator.async_refresh(),
    )
    assert sign_ins(patched_cloud) == 1
    assert coordinator.paused_since is not None


@pytest.mark.parametrize("restart", [False, True])
async def test_refused_renewal_asks_for_the_password(hass, patched_cloud, restart):
    entry = await setup(hass)
    patched_cloud.fail["/v1/refresh-token"] = (200, {"status": "error", "code": 1011})
    if restart:
        await hass.config_entries.async_unload(entry.entry_id)
        store = session_store(hass, entry.entry_id)
        saved = await store.async_load()
        saved["session"]["refresh_at"] = 0
        await store.async_save(saved)
        await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
    else:
        entry.runtime_data.client._refresh_at = 0
        await poll(hass)
    (flow,) = hass.config_entries.flow.async_progress()
    assert flow["context"]["source"] == "reauth"
    patched_cloud.fail.clear()
    await enter_password(hass)
    await poll(hass)
    assert hass.states.get(LOCK).state == "off"
