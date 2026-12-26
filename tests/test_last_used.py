"""When each key last opened the door."""

from .test_features import log
from .test_integration import poll, setup


def used(hass, sensor="fingerprints"):
    keys = hass.states.get(f"sensor.front_door_{sensor}").attributes["keys"]
    return {key["number"]: key.get("last_used") for key in keys}


def older(count, start):
    """Entries that say nothing about keys."""
    return [log(3, age=start + n) for n in range(count)]


async def test_looks_back_and_follows(hass, patched_cloud):
    patched_cloud.logs = [
        log(4, kind=4, index=1, age=10),
        *older(150, 100),
        log(4, kind=4, index=2, age=5000),
        log(4, kind=4, index=1, age=6000),
    ]
    entry = await setup(hass)
    first = used(hass)
    assert first[1]
    assert first[2] is None
    await poll(hass)
    assert used(hass)[2] is None  # a few pages at a time
    await poll(hass)
    assert used(hass)[2] < first[1]
    assert used(hass)[1] == first[1]

    # Missed while Home Assistant was off, and more than one page back.
    two = used(hass)[2]
    await hass.config_entries.async_unload(entry.entry_id)
    patched_cloud.logs = [
        *older(30, -40),
        log(4, kind=4, index=1, age=-5),
        *patched_cloud.logs,
    ]
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert used(hass)[2] == two  # remembered over the restart
    await poll(hass)
    assert used(hass)[1] > first[1]
    assert used(hass)[2] == two


async def test_reused_number_starts_again(hass, patched_cloud):
    patched_cloud.logs = [
        log(4, kind=4, index=1, age=20),
        log(4, kind=4, index=2, age=30),
    ]
    await setup(hass)
    assert all(used(hass).values())
    patched_cloud.logs.insert(0, log(14, kind=4, index=1, age=10))
    await poll(hass)
    assert used(hass)[1] is None
    assert used(hass)[2]
    patched_cloud.logs.insert(0, log(13, kind=4, index=255, age=5))
    await poll(hass)
    assert not any(used(hass).values())


async def test_pins_and_access_keys(hass, patched_cloud):
    await setup(hass)
    assert used(hass, "pin_codes") == {}

    # A PIN is added at the lock, then used.
    patched_cloud.extend["keys"].append(
        {"type": 0, "index": 1, "name": "Guest", "scheduletype": 1}
    )
    patched_cloud.logs.insert(0, log(14, kind=0, index=1, age=30))
    await poll(hass)
    await poll(hass)
    assert used(hass, "pin_codes") == {1: None}
    (card,) = used(hass, "access_keys")
    patched_cloud.logs.insert(0, log(4, kind=3, index=card, age=20))
    patched_cloud.logs.insert(0, log(4, kind=0, index=1, age=10))
    await poll(hass)
    assert used(hass, "pin_codes")[1] > used(hass, "access_keys")[card]
    assert not any(used(hass).values())  # fingerprint 1 is another key
    assert hass.states.get("sensor.front_door_last_unlocked_by").state == "PIN code 1"
    assert hass.states.get("sensor.front_door_last_unlocked_name").state == "Guest"

    # The temporary PIN is not one of the lock's own PINs.
    patched_cloud.logs.insert(0, log(4, kind=0, index=250))
    await poll(hass)
    assert set(used(hass, "pin_codes")) == {1}
