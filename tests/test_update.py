"""Firmware updates."""

from datetime import timedelta

import pytest
from homeassistant.exceptions import HomeAssistantError
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import async_fire_time_changed

from .conftest import LOCK_ID
from .test_integration import poll, setup

FIRMWARE = "update.front_door_firmware"


@pytest.fixture
def owned(patched_cloud):
    patched_cloud.shared = 0
    return patched_cloud


async def install(hass):
    await hass.services.async_call(
        "update", "install", {"entity_id": FIRMWARE}, blocking=True
    )
    await hass.async_block_till_done()


def paths(cloud):
    return [call[1] for call in cloud.calls]


async def test_up_to_date(hass, owned):
    await setup(hass)
    update = hass.states.get(FIRMWARE)
    assert update.state == "off"
    assert update.attributes["installed_version"] == "V1.0 - V2.0"
    assert update.attributes["latest_version"] == "V1.0 - V2.0"
    assert update.attributes["release_url"] is None
    await poll(hass)
    assert paths(owned).count("/v1/query-fw") == 1


async def test_older_firmware_is_not_offered(hass, owned):
    owned.newest = {LOCK_ID: "V0.9"}
    await setup(hass)
    assert hass.states.get(FIRMWARE).state == "off"


async def test_failed_check_leaves_the_lock_alone(hass, owned):
    owned.fail["/v1/query-fw"] = (502, b"")
    await setup(hass)
    assert hass.states.get(FIRMWARE).state == "unknown"
    assert hass.states.get("binary_sensor.front_door_lock").state == "off"


async def test_shared_lock_has_no_update(hass, patched_cloud):
    await setup(hass)
    assert hass.states.get(FIRMWARE) is None
    assert "/v1/query-fw" not in paths(patched_cloud)


async def test_install(hass, owned):
    owned.newest = {LOCK_ID: "V1.1"}
    entry = await setup(hass)
    update = hass.states.get(FIRMWARE)
    assert update.state == "on"
    assert update.attributes["latest_version"] == "V1.1 - V2.0"
    assert update.attributes["release_url"] == "https://example.com/notes"
    assert owned.confirmed == []

    await install(hass)
    assert owned.confirmed == [{LOCK_ID: "V1.1"}]
    assert hass.states.get(FIRMWARE).attributes["in_progress"] is True
    with pytest.raises(HomeAssistantError):
        await install(hass)
    assert len(owned.confirmed) == 1

    owned.extend["fwversion"] = "V1.1"
    entry.runtime_data._details_due.clear()
    await poll(hass)
    update = hass.states.get(FIRMWARE)
    assert (update.state, update.attributes["in_progress"]) == ("off", False)
    assert update.attributes["installed_version"] == "V1.1 - V2.0"


async def test_lock_that_never_updates_is_offered_again(hass, owned, freezer):
    owned.newest = {LOCK_ID: "V1.1"}
    await setup(hass)
    await install(hass)
    freezer.tick(timedelta(minutes=31))
    async_fire_time_changed(hass, dt_util.utcnow())
    await hass.async_block_till_done(wait_background_tasks=True)
    update = hass.states.get(FIRMWARE)
    assert (update.state, update.attributes["in_progress"]) == ("on", False)


@pytest.mark.parametrize("battery", [29, None])
async def test_low_battery_blocks_the_install(hass, owned, battery):
    owned.newest = {LOCK_ID: "V1.1"}
    owned.extend["battery"] = battery
    await setup(hass)
    with pytest.raises(HomeAssistantError, match="battery"):
        await install(hass)
    assert owned.confirmed == []


async def test_offline_lock_blocks_the_install(hass, owned):
    owned.newest = {LOCK_ID: "V1.1"}
    owned.status["onlineStatus"] = 1
    await setup(hass)
    with pytest.raises(HomeAssistantError, match="offline"):
        await install(hass)
    assert owned.confirmed == []


async def test_refused_install_is_reported(hass, owned):
    owned.newest = {LOCK_ID: "V1.1"}
    await setup(hass)
    owned.fail["/v2/upgrade-confirm"] = (
        200,
        {"status": "ok", "result": {"success": False}},
    )
    with pytest.raises(HomeAssistantError, match="refused"):
        await install(hass)
    assert hass.states.get(FIRMWARE).attributes["in_progress"] is False


async def test_old_offer_is_never_a_downgrade(hass, owned):
    owned.newest = {LOCK_ID: "V1.1"}
    entry = await setup(hass)
    assert hass.states.get(FIRMWARE).state == "on"
    # The app updates the lock further, and the next check fails.
    owned.extend["fwversion"] = "V1.2"
    owned.fail["/v1/query-fw"] = (502, b"")
    entry.runtime_data._details_due.clear()
    await poll(hass)
    update = hass.states.get(FIRMWARE)
    assert update.attributes["installed_version"] == "V1.2 - V2.0"
    assert update.state == "off"
    with pytest.raises(HomeAssistantError):
        await install(hass)
    assert owned.confirmed == []
