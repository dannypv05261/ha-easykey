"""The sensor that shows in or out for a while."""

from datetime import timedelta

import pytest
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import async_fire_time_changed

from .test_features import log, state
from .test_integration import poll, setup

SENSOR = "sensor.front_door_in_or_out"
TIMEOUT = "number.front_door_in_or_out_timeout"


async def later(hass, seconds):
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=seconds))
    await hass.async_block_till_done(wait_background_tasks=True)


async def set_timeout(hass, seconds):
    await hass.services.async_call(
        "number", "set_value", {"entity_id": TIMEOUT, "value": seconds}, blocking=True
    )
    await hass.async_block_till_done()
    assert float(state(hass, TIMEOUT)) == seconds


@pytest.mark.parametrize(
    ("kind", "shown"),
    [
        (11, "out"),
        (10, "out"),
        (2, "out"),
        (100, "out"),
        (4, "in"),
        (0, "in"),
        (3, "in"),
        (12, "in"),
        (99, "nothing"),
    ],
)
async def test_shows_the_direction_then_nothing(hass, patched_cloud, kind, shown):
    await setup(hass)
    assert float(state(hass, TIMEOUT)) == 30
    # The unlock already in the log is not new.
    assert state(hass, SENSOR) == "nothing"
    patched_cloud.logs = [log(23), log(4, age=5, kind=kind), *patched_cloud.logs]
    await poll(hass)
    assert state(hass, SENSOR) == shown
    await later(hass, 35)
    assert state(hass, SENSOR) == "nothing"


async def test_the_latest_unlock_counts(hass, patched_cloud):
    await setup(hass)
    patched_cloud.logs = [
        log(4, age=10, kind=4),
        log(4, age=20, kind=11),
        *patched_cloud.logs,
    ]
    await poll(hass)
    assert state(hass, SENSOR) == "in"
    patched_cloud.logs.insert(0, log(4, age=5, kind=11))
    await poll(hass)
    assert state(hass, SENSOR) == "out"


async def test_another_unlock_starts_the_time_again(hass, patched_cloud):
    await setup(hass)
    await set_timeout(hass, 120)
    patched_cloud.logs.insert(0, log(4, age=30, kind=11))
    await poll(hass)
    # A longer time tells the second timer from the first.
    await set_timeout(hass, 300)
    patched_cloud.logs.insert(0, log(4, age=20, kind=11))
    await poll(hass)
    await later(hass, 200)
    assert state(hass, SENSOR) == "out"
    await later(hass, 305)
    assert state(hass, SENSOR) == "nothing"


async def test_unavailable_with_the_lock(hass, patched_cloud):
    await setup(hass)
    await set_timeout(hass, 120)
    patched_cloud.logs.insert(0, log(4, age=30, kind=11))
    await poll(hass)
    patched_cloud.status["onlineStatus"] = 1
    await poll(hass)
    assert state(hass, "binary_sensor.front_door_connectivity") == "off"
    assert state(hass, SENSOR) == "unavailable"
    patched_cloud.status["onlineStatus"] = 2
    await poll(hass)
    assert state(hass, SENSOR) == "out"
    patched_cloud.fail["/v2/devstatus"] = (502, b"")
    await poll(hass)
    assert state(hass, SENSOR) == "unavailable"
    # The time also runs out meanwhile.
    await later(hass, 125)
    patched_cloud.fail.clear()
    await poll(hass)
    assert state(hass, SENSOR) == "nothing"


async def test_reload_stops_the_timer_and_keeps_the_setting(hass, patched_cloud):
    entry = await setup(hass)
    await set_timeout(hass, 90)
    patched_cloud.logs.insert(0, log(4, age=30, kind=11))
    await poll(hass)
    assert state(hass, SENSOR) == "out"
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert state(hass, SENSOR) == "nothing"
    assert float(state(hass, TIMEOUT)) == 90


def details(hass):
    attributes = hass.states.get(SENSOR).attributes
    return tuple(attributes[key] for key in ("user", "method", "key_number"))


async def test_who_unlocked_last(hass, patched_cloud):
    await setup(hass)
    nobody = (None, None, None)
    assert details(hass) == nobody
    assert hass.states.get(SENSOR).attributes["time"] is None
    patched_cloud.logs = [
        log(4, age=40, kind=4, index=2),
        log(4, age=45, kind=3, index=0),
        *patched_cloud.logs,
    ]
    await poll(hass)
    assert details(hass) == ("Left thumb", "fingerprint", 2)
    assert hass.states.get(SENSOR).attributes["time"].endswith("+08:00")
    patched_cloud.logs.insert(0, log(4, age=20, kind=11))
    await poll(hass)
    assert details(hass) == (None, "inside_button", None)
    await later(hass, 35)
    assert details(hass) == nobody
