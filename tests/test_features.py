"""Settings, keys, events and actions."""

import json
import re
import time
from pathlib import Path

import pytest
import voluptuous as vol
from homeassistant.components.frontend import DATA_EXTRA_MODULE_URL
from homeassistant.core import Context
from homeassistant.exceptions import (
    HomeAssistantError,
    ServiceValidationError,
)
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er

from custom_components.easykey import services
from custom_components.easykey.const import DOMAIN, EVENTS
from custom_components.easykey.diagnostics import (
    async_get_config_entry_diagnostics,
)

from .test_integration import poll, setup

EVENT = "event.front_door_activity"
FINGER = {"key_type": "fingerprint", "number": 2}


def state(hass, entity_id):
    return hass.states.get(entity_id).state


def lock_device(hass):
    entity = er.async_get(hass).async_get("binary_sensor.front_door_lock")
    return dr.async_get(hass).async_get(entity.device_id)


async def call(hass, action, *, response=False, context=None, **data):
    device = lock_device(hass)
    result = await hass.services.async_call(
        DOMAIN,
        action,
        {"device_id": device.id, **data},
        blocking=True,
        return_response=response,
        context=context,
    )
    await hass.async_block_till_done()
    return result


def log(event, *, age=0, kind=255, name=None, index=0):
    """A log entry; the lock writes its local clock, UTC+8, as epoch seconds."""
    seconds = int(time.time()) + 8 * 3600 - age
    return {
        "lockevent": event,
        "time": seconds,
        "type": kind,
        "index": index,
        "name": name,
    }


async def test_settings_and_keys(hass, patched_cloud):
    await setup(hass)
    prefix = "binary_sensor.front_door_"
    assert state(hass, prefix + "defence_mode") == "off"
    assert state(hass, prefix + "auto_lock") == "on"
    assert state(hass, prefix + "inside_deadlock") == "off"
    assert state(hass, prefix + "security_mode") == "off"
    assert state(hass, "sensor.front_door_network") == "TestWifi"
    assert state(hass, "sensor.front_door_wi_fi_signal") == "-49"
    assert state(hass, "sensor.front_door_voice") == "silent"
    assert state(hass, "sensor.front_door_language") == "English"
    device = lock_device(hass)
    assert (device.sw_version, device.hw_version) == ("V1.0 - V2.0", "V0.1 - V0.2")
    assert state(hass, "sensor.front_door_pin_codes") == "0"
    fingers = hass.states.get("sensor.front_door_fingerprints")
    assert fingers.state == "2"
    assert fingers.attributes["keys"] == [
        {"number": 1, "schedule": "always"},
        {"number": 2, "name": "Left thumb", "schedule": "always"},
    ]
    (card,) = hass.states.get("sensor.front_door_access_keys").attributes["keys"]
    assert card["start"] == "2025-12-25T00:00:00+08:00"


async def test_missing_settings_are_unknown(hass, patched_cloud):
    for field in ("autolock", "insidelock", "keys", "pushenable"):
        del patched_cloud.extend[field]
    await setup(hass)
    assert state(hass, "binary_sensor.front_door_auto_lock") == "unknown"
    assert state(hass, "binary_sensor.front_door_inside_deadlock") == "unknown"
    assert state(hass, "sensor.front_door_fingerprints") == "unknown"
    assert state(hass, "switch.front_door_official_app_notifications") == "unknown"


async def test_coercion_alert_is_off_until_first_set(hass, patched_cloud):
    del patched_cloud.extend["hijack"]
    await setup(hass)
    assert state(hass, "switch.front_door_coercion_alert") == "off"


async def test_each_new_log_entry_fires_once(hass, patched_cloud):
    await setup(hass)
    fired = []
    hass.bus.async_listen(
        "state_changed",
        lambda e: (
            fired.append(e.data["new_state"].attributes["event_type"])
            if e.data["entity_id"] == EVENT
            and e.data["new_state"].attributes.get("event_type")
            else None
        ),
    )
    assert state(hass, EVENT) == "unknown"
    patched_cloud.logs = [
        log(136, index=1),
        log(4, age=5, kind=4, name="Tester"),
        log(23, age=3600),
        *patched_cloud.logs,
    ]
    await poll(hass)
    await poll(hass)
    assert fired == ["unlocked", "wrong_code"]
    patched_cloud.logs.insert(0, log(23, index=2))
    await poll(hass)
    assert fired == ["unlocked", "wrong_code", "doorbell"]


@pytest.mark.parametrize(
    ("kind", "index", "name", "shown", "label", "number"),
    [
        (4, 2, None, "Fingerprint 2", "Left thumb", 2),
        (4, 2, "From log", "Fingerprint 2", "From log", 2),
        (4, 1, None, "Fingerprint 1", "Fingerprint 1", 1),
        (3, 0, None, "Access key 0", "Cleaner", 0),
        (10, 255, None, "Handle", "Handle", None),
        (0, 3, None, "PIN code 3", "PIN code 3", 3),
        (0, 250, None, "Temporary PIN", "Temporary PIN", 250),
        (0, 254, None, "Administrator PIN", "Administrator PIN", 254),
        (12, 255, None, "Temporary PIN", "Temporary PIN", None),
    ],
)
async def test_who_unlocked(
    hass, patched_cloud, kind, index, name, shown, label, number
):
    await setup(hass)
    unlock = log(4, age=5, kind=kind, index=index, name=name)
    patched_cloud.logs.insert(0, unlock)
    await poll(hass)
    assert state(hass, "sensor.front_door_last_unlocked_by") == shown
    assert state(hass, "sensor.front_door_last_unlocked_name") == label
    assert hass.states.get(EVENT).attributes["key_number"] == number
    patched_cloud.logs.insert(0, log(3))
    await poll(hass)
    assert state(hass, "sensor.front_door_last_unlocked_by") == shown
    assert state(hass, "sensor.front_door_last_unlocked_name") == label


async def test_changed_settings_follow_their_log_entry(hass, patched_cloud):
    await setup(hass)
    patched_cloud.extend["leavemode"] = 1
    patched_cloud.logs.insert(0, log(9))
    await poll(hass)
    await poll(hass)
    assert state(hass, "binary_sensor.front_door_defence_mode") == "on"


@pytest.mark.parametrize(
    ("entity", "field"),
    [("official_app_notifications", "pushenable"), ("coercion_alert", "hijack")],
)
async def test_cloud_switches(hass, patched_cloud, entity, field):
    await setup(hass)
    entity_id = f"switch.front_door_{entity}"
    for action, expected in (("on", 1), ("off", 0)):
        await hass.services.async_call(
            "switch", f"turn_{action}", {"entity_id": entity_id}, blocking=True
        )
        assert patched_cloud.extend[field] == expected
        assert state(hass, entity_id) == action


async def test_rename(hass, patched_cloud):
    await setup(hass)
    await call(hass, "rename_key", **FINGER, name=" Right thumb ")
    keys = hass.states.get("sensor.front_door_fingerprints").attributes["keys"]
    assert keys[1]["name"] == "Right thumb"
    with pytest.raises(ServiceValidationError):
        await call(hass, "rename_key", key_type="fingerprint", number=7, name="x")
    await call(hass, "rename_lock", name="Main door")
    device = lock_device(hass)
    assert device.name == "Main door"
    assert [c[1] for c in patched_cloud.calls].count("/v1/signin") == 1


async def test_temporary_pin_is_only_in_the_response(hass, patched_cloud, caplog):
    entry = await setup(hass)
    answer = await call(hass, "create_temporary_pin", response=True)
    assert answer == {"pin": "00123456", "valid_minutes": 30}
    states = json.dumps([s.as_dict() for s in hass.states.async_all()], default=str)
    diagnostics = json.dumps(await async_get_config_entry_diagnostics(hass, entry))
    logs = [
        record.getMessage()
        for record in caplog.records
        if record.name.startswith("custom_components")
    ]
    for text in (states, diagnostics, *logs):
        assert "00123456" not in text
        assert "secret-one" not in text
    for private in ("Left thumb", "Cleaner", "TestWifi"):
        assert private not in diagnostics


async def test_coercion_alerts(hass, patched_cloud):
    await setup(hass)
    await call(hass, "set_coercion_alert", **FINGER, email="a@example.com")
    await call(hass, "set_coercion_alert", **FINGER, email="b@example.com", name="Me")
    (alert,) = patched_cloud.alerts
    assert (alert["type"], alert["index"], alert["mode"]) == (4, 2, 1)
    answer = await call(hass, "get_coercion_alerts", response=True)
    assert answer["alerts"] == [
        {
            **FINGER,
            "account": "b@example.com",
            "country_code": None,
            "name": "Me",
            "address": "",
        }
    ]
    await call(hass, "remove_coercion_alert", **FINGER)
    assert patched_cloud.alerts == []
    with pytest.raises(ServiceValidationError):
        await call(hass, "remove_coercion_alert", **FINGER)


async def test_coercion_alert_by_phone(hass, patched_cloud):
    await setup(hass)
    await call(
        hass, "set_coercion_alert", **FINGER, phone="5550 1234", country_code="+65"
    )
    (alert,) = patched_cloud.alerts
    assert (alert["mode"], alert["prefix"], alert["account"]) == (2, "65", "55501234")
    answer = await call(hass, "get_coercion_alerts", response=True)
    assert answer["alerts"][0]["country_code"] == "65"
    for contact in (
        {},
        {"phone": "55501234"},
        {"country_code": "65"},
        {"phone": "call me", "country_code": "65"},
        {"phone": "55501234", "country_code": "65", "email": "a@example.com"},
    ):
        with pytest.raises(vol.Invalid):
            await call(hass, "set_coercion_alert", **FINGER, **contact)


async def test_actions_need_an_administrator(hass, patched_cloud, hass_read_only_user):
    await setup(hass)
    with pytest.raises(HomeAssistantError, match="not allowed"):
        await call(
            hass,
            "create_temporary_pin",
            response=True,
            context=Context(user_id=hass_read_only_user.id),
        )
    assert "/v1/dev/rpassword" not in [c[1] for c in patched_cloud.calls]


async def test_commands_never_sign_the_phone_out(hass, patched_cloud):
    entry = await setup(hass)
    patched_cloud.token_number += 1
    for _ in range(2):
        with pytest.raises(HomeAssistantError, match="signed out"):
            await call(hass, "create_temporary_pin", response=True)
    assert entry.runtime_data.paused_since is not None
    assert [c[1] for c in patched_cloud.calls].count("/v1/signin") == 1


async def test_refused_command_is_reported(hass, patched_cloud):
    await setup(hass)
    patched_cloud.fail["/v3/dev/postinfo"] = (200, {"status": "error", "code": 5})
    with pytest.raises(HomeAssistantError, match="code 5"):
        await hass.services.async_call(
            "switch",
            "turn_on",
            {"entity_id": "switch.front_door_coercion_alert"},
            blocking=True,
        )
    assert state(hass, "switch.front_door_coercion_alert") == "off"


async def test_no_call_can_delete_the_account_or_change_keys(hass, patched_cloud):
    folder = Path(services.__file__).parent
    for file in folder.glob("*.py"):
        for path in ("/v3/logout", "/v1/fast-logout", "/dev/postkeys"):
            assert f'"{path}"' not in file.read_text()


async def test_everything_has_a_name(hass, patched_cloud):
    entry = await setup(hass)
    names = json.loads(
        (Path(services.__file__).parent / "translations/en.json").read_text()
    )
    for entity in er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id):
        if entity.translation_key:
            assert entity.translation_key in names["entity"][entity.domain]
    assert set(names["services"]) == set(hass.services.async_services()[DOMAIN])
    assert set(EVENTS.values()) < set(
        names["entity"]["sensor"]["last_activity"]["state"]
    )


async def test_history(hass, patched_cloud, hass_read_only_user):
    await setup(hass)
    patched_cloud.logs = [
        log(14, age=60, kind=4, index=2),
        log(4, age=120, kind=4, index=1),
        log(28, age=180),
        *(log(3, age=200 + i) for i in range(20)),
    ]
    reader = Context(user_id=hass_read_only_user.id)
    first = await call(hass, "get_history", response=True, context=reader)
    added, unlocked, menu = first["entries"][:3]
    assert (added["event"], added["user"]) == ("key_added", "Left thumb")
    assert (added["key_type"], added["key_number"]) == ("fingerprint", 2)
    assert (unlocked["method"], unlocked["key_number"]) == ("fingerprint", 1)
    assert unlocked["time"].endswith("+08:00")
    assert (menu["event"], menu["key_type"]) == ("admin_mode_on", None)
    assert (len(first["entries"]), first["more"]) == (20, True)
    last = await call(hass, "get_history", response=True, page=2)
    assert (len(last["entries"]), last["more"]) == (3, False)


async def test_everything_has_an_icon(hass, patched_cloud):
    patched_cloud.shared = 0
    entry = await setup(hass)
    icons = json.loads((Path(services.__file__).parent / "icons.json").read_text())
    for entity in er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id):
        if entity.translation_key and not entity.original_device_class:
            assert entity.translation_key in icons["entity"][entity.domain]
    assert set(icons["services"]) == set(hass.services.async_services()[DOMAIN])


def test_manifest_has_what_the_marketplace_needs():
    folder = Path(services.__file__).parent
    manifest = json.loads((folder / "manifest.json").read_text())
    for key in ("documentation", "issue_tracker", "codeowners", "name", "version"):
        assert manifest[key]
    assert (folder / "brand/icon.png").is_file()


async def test_card_is_served_and_loaded(hass, patched_cloud, hass_client):
    def loaded():
        return [u for u in hass.data[DATA_EXTRA_MODULE_URL].urls if DOMAIN in u]

    entry = await setup(hass)
    (url,) = loaded()
    response = await (await hass_client()).get(url)
    assert response.status == 200
    assert "javascript" in response.headers["Content-Type"]
    script = await response.text()
    names = json.loads(
        (Path(services.__file__).parent / "translations/en.json").read_text()
    )
    called = set(re.findall(r'_(?:call|changeSharing)\(\s*"(\w+)"', script))
    assert called == set(names["services"])
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert loaded() == []
