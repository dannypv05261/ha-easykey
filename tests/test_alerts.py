"""Notifications to phones."""

import re
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace

import pytest
import voluptuous as vol
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_mock_service,
)

from custom_components.easykey import alerts
from custom_components.easykey.const import ALERTS, DOMAIN, EVENTS

from .test_features import call, log
from .test_integration import poll, setup
from .test_session import enter_password, press_sign_out

OFF_IN_TESTS = (
    "came_in",
    "went_out",
    "doorbell",
    "key_changed",
    "key_deleted",
    "auto_lock_off",
    "infrared_off",
    "vibration_off",
)


@pytest.fixture
def clock(monkeypatch):
    """A clock for the alerts alone; call it to move on by some minutes."""
    now = [1_800_000_000.0]
    monkeypatch.setattr(alerts, "time", SimpleNamespace(time=lambda: now[0]))

    def forward(minutes):
        now[0] += minutes * 60

    return forward


@pytest.fixture
async def phone(hass, patched_cloud, clock):
    """Choose a phone in the settings; returns the messages it receives."""
    entry = await setup(hass)
    mobile = MockConfigEntry(domain="mobile_app")
    mobile.add_to_hass(hass)
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=mobile.entry_id, identifiers={("mobile_app", "phone")}
    )
    hass.data["mobile_app"] = {
        "devices": {"hook": device},
        "notify": SimpleNamespace(registered_targets={"mobile_app_phone": "hook"}),
    }
    calls = async_mock_service(hass, "notify", "mobile_app_phone")
    flow = await hass.config_entries.options.async_init(entry.entry_id)
    await hass.config_entries.options.async_configure(
        flow["flow_id"], {"phones": [device.id]}
    )
    await hass.async_block_till_done()

    # Some on and some off, to tell them apart.
    main = er.async_get(hass).async_get_entity_id(
        "switch", DOMAIN, "TESTLOCK0001_ha_alerts"
    )
    await hass.services.async_call(
        "switch", "turn_on", {"entity_id": main}, blocking=True
    )
    await hass.async_block_till_done(wait_background_tasks=True)
    alerts.set_lock_options(
        hass, entry, "TESTLOCK0001", dict.fromkeys(OFF_IN_TESTS, False)
    )
    await hass.async_block_till_done()

    def received():
        texts = [call.data["message"] for call in calls]
        calls.clear()
        return texts

    received.calls = calls
    received.entry = entry
    received.mobile = mobile
    received.device = device
    return received


async def switch(hass, alert, on):
    registry = er.async_get(hass)
    entity_id = registry.async_get_entity_id(
        "switch", DOMAIN, f"TESTLOCK0001_alert_{alert}"
    )
    await hass.services.async_call(
        "switch",
        "turn_on" if on else "turn_off",
        {"entity_id": entity_id},
        blocking=True,
    )
    await hass.async_block_till_done()
    assert hass.states.get(entity_id).state == ("on" if on else "off")
    assert hass.states.get(entity_id).attributes["phones"] == 1


async def limit(hass, key, value):
    entity_id = er.async_get(hass).async_get_entity_id(
        "number", DOMAIN, f"TESTLOCK0001_{key}"
    )
    await hass.services.async_call(
        "number", "set_value", {"entity_id": entity_id, "value": value}, blocking=True
    )
    await hass.async_block_till_done()
    assert float(hass.states.get(entity_id).state) == value


async def test_activity(hass, patched_cloud, phone):
    patched_cloud.logs = [
        log(23, age=1),  # not in the same second as the one below
        log(14, age=2, kind=4, index=5),
        log(28, age=3),
        *patched_cloud.logs,
    ]
    await poll(hass)
    assert phone.calls[0].data["title"] == "Front door"
    opened, added = phone()  # the doorbell is off at first
    assert opened.startswith("Opened the lock's settings menu at ")
    assert added.startswith("Key added: fingerprint 5 at ")

    await switch(hass, "doorbell", True)
    await switch(hass, "key_added", False)
    patched_cloud.logs = [log(23), log(14, kind=4, index=6), *patched_cloud.logs]
    await poll(hass)
    (text,) = phone()
    assert text.startswith("Doorbell at ")


async def test_in_and_out(hass, patched_cloud, phone):
    ages = iter(range(60, 0, -5))

    def opened(kind, index=255):
        entry = log(4, age=next(ages), kind=kind, index=index)
        patched_cloud.logs.insert(0, entry)

    opened(4, 0)
    await poll(hass)
    assert phone() == []  # both are off at first

    await switch(hass, "came_in", True)
    opened(4, 2)
    await poll(hass)
    (text,) = phone()
    assert text.startswith("Someone came in: ")
    opened(11)
    await poll(hass)
    assert phone() == []

    await switch(hass, "went_out", True)
    await switch(hass, "came_in", False)
    for kind, how in ((11, "inside button"), (10, "handle"), (2, "manual")):
        opened(kind)
        await poll(hass)
        (text,) = phone()
        assert text.startswith(f"Someone went out: {how} at ")
    opened(4, 3)
    await poll(hass)
    assert phone() == []


@pytest.mark.parametrize(
    ("code", "kind", "index", "expected"),
    [
        (4, 0, 254, "Someone came in: Administrator PIN at "),
        (4, 0, 250, "Someone came in: Temporary PIN at "),
        (4, 0, 252, "Someone came in: One-time PIN at "),
        (4, 0, 3, "Someone came in: PIN code 3 at "),
        (4, 4, 254, "Someone came in: fingerprint 254 at "),
        (13, 0, 255, "Key deleted: all PIN codes at "),
        (13, 3, 255, "Key deleted: all access keys at "),
        (13, 4, 255, "Key deleted: all fingerprints at "),
        (13, 7, 255, "Key deleted: all faces at "),
    ],
)
async def test_special_key_numbers(
    hass, patched_cloud, phone, code, kind, index, expected
):
    await switch(hass, "came_in", True)
    await switch(hass, "key_deleted", True)
    patched_cloud.logs.insert(0, log(code, kind=kind, index=index))
    await poll(hass)
    (text,) = phone()
    assert text.startswith(expected)


async def test_old_switch_is_removed(hass, patched_cloud, phone):
    registry = er.async_get(hass)
    old = registry.async_get_or_create(
        "switch", DOMAIN, "TESTLOCK0001_alert_unlocked", config_entry=phone.entry
    )
    await hass.config_entries.async_reload(phone.entry.entry_id)
    await hass.async_block_till_done()
    assert registry.async_get(old.entity_id) is None


async def test_all_alerts(hass, patched_cloud, phone):
    def states():
        entry_id = phone.entry.entry_id
        return {
            entity.unique_id.removeprefix("TESTLOCK0001_alert_"): (
                hass.states.get(entity.entity_id).state
            )
            for entity in er.async_entries_for_config_entry(
                er.async_get(hass), entry_id
            )
            if entity.domain == "switch"
            and "_alert_" in entity.unique_id
            and "quiet" not in entity.unique_id
            and "alarms_ring" not in entity.unique_id
        }

    assert states()["all"] == "off"  # some are off at first
    await switch(hass, "all", True)
    assert set(states()) == {"all", *ALERTS}
    assert set(states().values()) == {"on"}
    await switch(hass, "doorbell", False)
    assert states()["all"] == "off"
    assert states()["tamper"] == "on"
    await switch(hass, "all", True)
    await switch(hass, "all", False)
    assert set(states().values()) == {"off"}
    patched_cloud.logs.insert(0, log(131))
    await poll(hass)
    assert phone() == []


async def test_alerts_are_a_device_under_the_lock(hass, patched_cloud, phone):
    registry = dr.async_get(hass)
    lock, alerts_device = (
        registry.async_get(
            er.async_get(hass)
            .async_get(
                er.async_get(hass).async_get_entity_id(
                    domain, DOMAIN, f"TESTLOCK0001_{key}"
                )
            )
            .device_id
        )
        for domain, key in (("sensor", "fingerprints"), ("switch", "alert_all"))
    )
    assert alerts_device.parent_device_id == lock.id
    assert alerts_device.name == "HA Alerts"
    # An action accepts either one.
    result = await hass.services.async_call(
        DOMAIN,
        "get_history",
        {"device_id": alerts_device.id},
        blocking=True,
        return_response=True,
    )
    assert result["entries"]


@pytest.mark.parametrize(
    ("start", "end", "now", "quiet"),
    [
        ("23:00:00", "07:00:00", "22:59", False),
        ("23:00:00", "07:00:00", "23:00", True),
        ("23:00:00", "07:00:00", "03:00", True),
        ("23:00:00", "07:00:00", "07:00", False),
        ("13:00:00", "15:00:00", "14:00", True),
        ("13:00:00", "15:00:00", "15:00", False),
        ("13:00:00", "15:00:00", "03:00", False),
    ],
)
async def test_quiet_hours(
    hass, patched_cloud, phone, monkeypatch, start, end, now, quiet
):
    def sent():
        silent = {
            call.data["message"].split(" at ")[0]: (
                call.data["data"].get("push", {}).get("sound") == "none"
                and call.data["data"].get("importance") == "low"
            )
            for call in phone.calls
        }
        phone.calls.clear()
        return silent

    moment = datetime.fromisoformat(f"2026-12-25T{now}")
    monkeypatch.setattr(alerts, "dt_util", SimpleNamespace(now=lambda: moment))
    for key, value in (("start", start), ("end", end)):
        entity_id = er.async_get(hass).async_get_entity_id(
            "time", DOMAIN, f"TESTLOCK0001_alert_quiet_{key}"
        )
        await hass.services.async_call(
            "time", "set_value", {"entity_id": entity_id, "time": value}, blocking=True
        )
        await hass.async_block_till_done()
        assert hass.states.get(entity_id).state == value

    def happen(age):
        patched_cloud.logs = [
            log(131, age=age),
            log(17, age=age + 1),
            *patched_cloud.logs,
        ]

    happen(40)
    await poll(hass)
    assert set(sent().values()) == {False}  # off at first

    await switch(hass, "quiet_hours", True)
    happen(30)
    await poll(hass)
    assert sent() == {"Tamper alarm": False, "Factory reset": quiet}

    await switch(hass, "alarms_ring", False)
    happen(20)
    await poll(hass)
    assert sent() == {"Tamper alarm": quiet, "Factory reset": quiet}


async def minutes(hass, clock, count):
    for _ in range(count):
        clock(1)
        await poll(hass)


async def test_left_unlocked(hass, patched_cloud, phone, clock):
    await limit(hass, "alert_unlocked_minutes", 15)
    patched_cloud.status["lockStatus"] = 1
    await poll(hass)
    await minutes(hass, clock, 14)
    assert phone() == []
    await minutes(hass, clock, 1)
    assert phone() == ["The door has been unlocked for 15 minutes"]
    await minutes(hass, clock, 20)
    assert phone() == []

    # Locking starts the count again.
    patched_cloud.status["lockStatus"] = 0
    await poll(hass)
    patched_cloud.status["lockStatus"] = 1
    await poll(hass)
    await minutes(hass, clock, 15)
    assert len(phone()) == 1

    # Nobody saw the door for hours, so the count starts again.
    clock(180)
    await poll(hass)
    await minutes(hass, clock, 14)
    assert phone() == []
    await minutes(hass, clock, 1)
    assert len(phone()) == 1


async def test_offline_and_back(hass, patched_cloud, phone, clock):
    # A short gap is not worth a message.
    patched_cloud.status["onlineStatus"] = 1
    await poll(hass)
    clock(2)
    patched_cloud.status["onlineStatus"] = 2
    await poll(hass)
    assert phone() == []

    patched_cloud.status["onlineStatus"] = 1
    await poll(hass)
    clock(3)
    await poll(hass)
    assert phone() == ["The lock is offline"]

    # A restart neither repeats the alert nor forgets to say that it is back.
    await hass.config_entries.async_reload(phone.entry.entry_id)
    await hass.async_block_till_done()
    await poll(hass)
    assert phone() == []
    patched_cloud.status["onlineStatus"] = 2
    await poll(hass)
    assert phone() == ["The lock is back online"]


async def test_battery(hass, patched_cloud, phone):
    async def level(value):
        patched_cloud.extend["battery"] = value
        phone.entry.runtime_data._details_due.clear()
        await poll(hass)
        return phone()

    assert await level(20) == []
    assert await level(19) == ["Low battery: 19%"]
    assert await level(21) == []
    assert await level(18) == []
    assert await level(100) == []
    await limit(hass, "alert_battery_level", 50)
    assert await level(49) == ["Low battery: 49%"]
    # The lock's own warning is not a second alert.
    patched_cloud.logs.insert(0, log(129))
    assert await level(48) == []

    # The lock can warn above our limit; its next warning is not news.
    await level(100)
    await limit(hass, "alert_battery_level", 20)
    patched_cloud.logs.insert(0, log(129, age=20))
    assert await level(40) == ["Low battery: 40%"]
    assert await level(40) == []
    patched_cloud.logs.insert(0, log(129, age=10))
    assert await level(40) == []


async def test_failed_phone_does_not_reach_the_log(hass, patched_cloud, phone, caplog):
    async def fail(call):
        raise HomeAssistantError("Device with webhook id secret-hook not connected")

    hass.services.async_register("notify", "mobile_app_phone", fail)
    patched_cloud.logs.insert(0, log(17))
    await poll(hass)
    assert "Could not send a lock alert to a device: HomeAssistantError" in caplog.text
    ours = [r for r in caplog.records if "easykey" in r.name]
    assert ours and not any("secret-hook" in r.getMessage() or r.exc_info for r in ours)


async def test_signed_out(hass, patched_cloud, phone):
    patched_cloud.token_number += 1  # a phone signs in
    await poll(hass)
    (text,) = phone()
    assert text.startswith("Home Assistant was signed out")
    await poll(hass)
    await hass.config_entries.async_reload(phone.entry.entry_id)
    await hass.async_block_till_done()
    assert phone() == []

    # Signing out here is no surprise.
    await enter_password(hass)
    await press_sign_out(hass)
    assert phone() == []

    await enter_password(hass)
    patched_cloud.token_number += 1
    await poll(hass)
    assert len(phone()) == 1


async def test_no_phone_and_a_removed_phone(hass, patched_cloud, phone, caplog):
    hass.data["mobile_app"]["devices"].clear()
    patched_cloud.logs.insert(0, log(17))
    await poll(hass)
    assert phone() == []
    assert "cannot be notified" in caplog.text
    flow = await hass.config_entries.options.async_init(phone.entry.entry_id)
    await hass.config_entries.options.async_configure(flow["flow_id"], {})
    caplog.clear()
    patched_cloud.logs.insert(0, log(131))
    await poll(hass)
    assert "cannot be notified" not in caplog.text


def test_card_has_a_switch_for_every_alert():
    card = (Path(alerts.__file__).parent / "card.js").read_text()
    shown = re.findall(r'\["alert_(\w+)", "', card)
    assert sorted(shown) == sorted(ALERTS)
    own = {"came_in", "went_out", "left_unlocked", "offline", "battery", "signed_out"}
    assert set(ALERTS) - own <= set(EVENTS.values())


async def test_controls_on_the_alerts_page(hass, patched_cloud, phone):
    assert {
        entry.unique_id.removeprefix("TESTLOCK0001_alert_")
        for entry in er.async_get(hass).entities.values()
        if "_alert_" in entry.unique_id and entry.entity_category is None
    } == {"all", "quiet_hours", "alarms_ring", "quiet_start", "quiet_end"}


async def test_nothing_is_lost_or_repeated_around_a_reload(hass, patched_cloud, phone):
    patched_cloud.logs.insert(0, log(131))
    await hass.config_entries.async_reload(phone.entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    (text,) = phone()
    assert text.startswith("Tamper alarm at ")
    await hass.config_entries.async_reload(phone.entry.entry_id)
    await poll(hass)
    assert phone() == []


CAME_IN = "TESTLOCK0001_alert_came_in"


def ignored(hass):
    entity_id = er.async_get(hass).async_get_entity_id("switch", DOMAIN, CAME_IN)
    return hass.states.get(entity_id).attributes["ignored_keys"]


@pytest.fixture
async def people(hass, patched_cloud, phone):
    """Leave some keys out; returns a way to open the door and see who was told."""
    await switch(hass, "came_in", True)
    ages = iter(range(300, 0, -5))

    async def leave_out(*keys):
        await call(hass, "choose_people", ignored_keys=list(keys))
        assert ignored(hass) == sorted(keys)

    async def happen(*entries):
        for event, kind, index in entries:
            entry = log(event, age=next(ages), kind=kind, index=index)
            patched_cloud.logs.insert(0, entry)
        await poll(hass)
        return [text.split(" at ")[0] for text in phone()]

    return SimpleNamespace(leave_out=leave_out, happen=happen)


async def test_only_chosen_people(hass, people):
    assert ignored(hass) == []
    await people.leave_out("fingerprint_2", "card_0")
    told = await people.happen((4, 4, 2), (4, 4, 1), (4, 3, 0), (4, 12, 255))
    assert told == ["Someone came in: fingerprint 1", "Someone came in: temporary pin"]
    # Not one of the keys, and a PIN the lock keeps for itself.
    await people.leave_out("other")
    told = await people.happen((4, 12, 255), (4, 0, 254), (4, 99, 255), (4, 4, 2))
    assert told == ["Someone came in: Left thumb"]
    await people.leave_out()
    assert len(await people.happen((4, 4, 2), (4, 0, 254))) == 2


async def test_leaving_out_is_only_about_coming_in(hass, people):
    await switch(hass, "went_out", True)
    await switch(hass, "key_changed", True)
    await people.leave_out("fingerprint_2", "other")
    told = await people.happen((4, 11, 255), (24, 4, 2))
    assert len(told) == 2


@pytest.mark.parametrize("event", [13, 14])
@pytest.mark.parametrize("number", [2, 255])
async def test_a_reused_number_is_a_new_person(hass, people, event, number):
    await people.leave_out("card_0", "fingerprint_2")
    told = await people.happen((event, 4, number), (4, 4, 2))
    assert told[-1] == "Someone came in: Left thumb"
    assert ignored(hass) == ["card_0"]


async def test_a_number_reused_long_ago_is_a_new_person(hass, patched_cloud, people):
    await people.leave_out("fingerprint_2")
    patched_cloud.logs.insert(0, log(14, age=3600, kind=4, index=2))
    assert await people.happen() == []
    assert ignored(hass) == []


async def test_a_number_reused_while_off_is_a_new_person(
    hass, patched_cloud, people, phone
):
    await people.leave_out("fingerprint_2")
    await hass.config_entries.async_unload(phone.entry.entry_id)
    patched_cloud.logs.insert(0, log(14, age=3600, kind=4, index=2))
    await hass.config_entries.async_setup(phone.entry.entry_id)
    await hass.async_block_till_done()
    assert ignored(hass) == []


async def test_a_deleted_key_is_forgotten(hass, patched_cloud, people):
    await people.leave_out("fingerprint_2", "other")
    keys = patched_cloud.extend["keys"]
    patched_cloud.extend["keys"] = [key for key in keys if key["index"] != 2]
    # Another activity makes the poll after it read the keys again.
    await people.happen((23, 255, 0))
    await people.happen()
    assert ignored(hass) == ["other"]


async def test_choice_survives_a_reload(hass, people, phone):
    await people.leave_out("fingerprint_2")
    await hass.config_entries.async_reload(phone.entry.entry_id)
    await hass.async_block_till_done()
    assert ignored(hass) == ["fingerprint_2"]
    assert await people.happen((4, 4, 2)) == []


async def test_unknown_people_are_refused(hass, people):
    with pytest.raises(ServiceValidationError):
        await call(hass, "choose_people", ignored_keys=["fingerprint_9"])
    with pytest.raises(vol.Invalid):
        await call(hass, "choose_people", ignored_keys=["Mum"])
    assert ignored(hass) == []


async def test_new_keys_can_start_turned_off(hass, patched_cloud, people):
    await people.leave_out("card_0", "new")
    # Added and used in one poll, before the list of keys has it.
    told = await people.happen((14, 4, 3), (4, 4, 3), (4, 4, 2))
    assert told == ["Key added: fingerprint 3", "Someone came in: Left thumb"]
    assert ignored(hass) == ["card_0", "fingerprint_3", "new"]
    patched_cloud.extend["keys"].append({"type": 4, "index": 3, "scheduletype": 1})
    assert await people.happen((4, 4, 3)) == []
    # Turned on by hand, it stays on.
    await people.leave_out("card_0", "new")
    assert await people.happen((4, 4, 3)) == ["Someone came in: fingerprint 3"]
    await people.happen((13, 4, 3))
    assert ignored(hass) == ["card_0", "new"]


async def test_an_added_and_deleted_key_is_forgotten(hass, people):
    await people.leave_out("new")
    await people.happen((14, 4, 5), (13, 4, 5))
    assert ignored(hass) == ["new"]


async def my_alerts(hass, client, **changes):
    device = dr.async_get(hass).async_get_device_by_identifier(
        (DOMAIN, "TESTLOCK0001"), hass.config_entries.async_entries(DOMAIN)[0].entry_id
    )
    await client.send_json_auto_id(
        {"type": "easykey/my_alerts", "device_id": device.id, **changes}
    )
    return await client.receive_json()


async def test_people_turn_alerts_off_for_themselves(
    hass,
    patched_cloud,
    phone,
    hass_ws_client,
    hass_admin_user,
    hass_read_only_user,
    hass_read_only_access_token,
):
    entry = phone.entry
    hass.config_entries.async_update_entry(
        phone.mobile, data={"user_id": hass_admin_user.id}
    )
    other = MockConfigEntry(
        domain="mobile_app", data={"user_id": hass_read_only_user.id}
    )
    other.add_to_hass(hass)
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=other.entry_id, identifiers={("mobile_app", "other")}
    )
    hass.data["mobile_app"]["devices"]["hook2"] = device
    hass.data["mobile_app"]["notify"].registered_targets["mobile_app_other"] = "hook2"
    theirs = async_mock_service(hass, "notify", "mobile_app_other")
    hass.config_entries.async_update_entry(
        entry, options={**entry.options, "phones": [phone.device.id, device.id]}
    )
    admin = await hass_ws_client(hass)
    member = await hass_ws_client(hass, hass_read_only_access_token)
    nothing = {"muted": [], "phones": 1}
    assert (await my_alerts(hass, member))["result"] == nothing

    # Without any permission, and only for themselves.
    result = (
        await my_alerts(hass, member, change={"wrong_code": False, "signed_out": False})
    )["result"]
    assert result == {"muted": ["signed_out", "wrong_code"], "phones": 1}
    assert (await my_alerts(hass, admin))["result"] == nothing
    patched_cloud.logs = [log(136, age=1), log(28, age=2), *patched_cloud.logs]
    await poll(hass)
    assert len(phone()) == 2
    (call_,) = theirs
    assert call_.data["message"].startswith("Opened the lock's settings menu")
    theirs.clear()

    # It outlives the settings form and a reload, and also covers the account.
    flow = await hass.config_entries.options.async_init(entry.entry_id)
    await hass.config_entries.options.async_configure(
        flow["flow_id"], {"phones": [phone.device.id, device.id]}
    )
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert (await my_alerts(hass, member))["result"]["muted"] == result["muted"]
    patched_cloud.fail["/v2/devstatus"] = (401, b"")
    await poll(hass)
    assert phone() == [alerts.SIGNED_OUT]
    assert theirs == []


async def test_my_alerts_refuses_nonsense(hass, phone, hass_ws_client):
    client = await hass_ws_client(hass)
    answer = await my_alerts(hass, client, change={"everything": False})
    assert answer["error"]["code"] == "invalid_format"
    answer = await my_alerts(hass, client, device_id="other")
    assert answer["error"]["code"] == "not_found"
    assert "muted" not in phone.entry.options


async def test_deleted_users_are_forgotten(hass, phone, hass_ws_client):
    entry = phone.entry
    hass.config_entries.async_update_entry(
        entry,
        options={**entry.options, "muted": {"gone": {"TESTLOCK0001": ["battery"]}}},
    )
    client = await hass_ws_client(hass)
    await my_alerts(hass, client, change={"offline": False})
    assert list(entry.options["muted"].values()) == [{"TESTLOCK0001": ["offline"]}]


async def test_my_alerts_changes_only_what_was_switched(hass, phone, hass_ws_client):
    # As from two devices, neither of which knows what the other did.
    first, second = await hass_ws_client(hass), await hass_ws_client(hass)
    await my_alerts(hass, first, change={"battery": False})
    answer = await my_alerts(hass, second, change={"offline": False})
    assert answer["result"]["muted"] == ["battery", "offline"]
    answer = await my_alerts(hass, first, change={"battery": True})
    assert answer["result"]["muted"] == ["offline"]
