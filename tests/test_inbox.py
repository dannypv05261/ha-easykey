"""The app's inbox, and its notification switch for the account."""

from urllib.parse import urlsplit

import pytest
from homeassistant.core import Context
from homeassistant.exceptions import HomeAssistantError

from custom_components.easykey.coordinator import session_store

from .conftest import LOCK_ID
from .test_features import call
from .test_integration import poll, setup

SWITCH = "switch.easykey_account_official_account_notifications"


def message(number, **values):
    return {
        "did": LOCK_ID,
        "emType": "80063",
        "title": "Front door",
        "body": f"Message {number}",
        "ctime": f"20261225{number:06}",
        "localtime": 1766620800000,
        **values,
    }


async def test_lock_messages(hass, patched_cloud):
    patched_cloud.messages["lock"] = [message(n) for n in range(245, 200, -1)]
    await setup(hass)
    texts, before = [], {}
    for size in (20, 20, 5):
        page = await call(hass, "get_messages", response=True, **before)
        assert len(page["messages"]) == size
        texts += [m["text"] for m in page["messages"]]
        before = {"before": page["before"]}
    assert page["before"] is None
    assert texts == [f"Message {n}" for n in range(245, 200, -1)]
    assert page["messages"][0] == {
        "type": "unlocked",
        "time": "2025-12-25T00:00:00+08:00",
        "title": "Front door",
        "text": "Message 205",
    }
    hosts = {c[0] for c in patched_cloud.calls if c[1] == "/v1/9/alarms-list"}
    assert hosts == {"emc-test.cone-x.com"}


async def test_account_messages(hass, patched_cloud):
    patched_cloud.messages["account"] = [
        {"emType": "90020", "title": "New", "cts": 1766620800000, "ctime": "2"},
        {"emType": "new-kind", "body": "Only text", "cts": "?", "ctime": "1"},
    ]
    await setup(hass)
    page = await call(hass, "get_messages", response=True, source="account")
    assert page["messages"] == [
        {
            "type": "signed_in",
            "time": "2025-12-25T08:00:00+08:00",
            "title": "New",
            "text": None,
        },
        {"type": "other", "time": None, "title": None, "text": "Only text"},
    ]
    assert patched_cloud.calls[-1][0] == "emc-portal-test.cone-x.com"


async def test_message_without_lock_time(hass, patched_cloud):
    patched_cloud.messages["lock"] = [message(1, localtime=0)]
    await setup(hass)
    page = await call(hass, "get_messages", response=True)
    assert page["messages"][0]["time"] == "2026-12-25T00:00:01+08:00"


async def test_refused_inbox_does_not_sign_out(hass, patched_cloud):
    entry = await setup(hass)
    patched_cloud.fail["/v1/9/alarms-list"] = (200, {"status": "error", "code": 1101})
    with pytest.raises(HomeAssistantError, match="1101"):
        await call(hass, "get_messages", response=True)
    assert entry.runtime_data.paused_since is None
    assert not hass.config_entries.flow.async_progress()


async def test_only_administrators_read_the_inbox(
    hass, patched_cloud, hass_read_only_user
):
    await setup(hass)
    context = Context(user_id=hass_read_only_user.id)
    with pytest.raises(HomeAssistantError, match="not allowed"):
        await call(hass, "get_messages", response=True, context=context)


async def test_account_notifications(hass, patched_cloud):
    entry = await setup(hass)
    assert hass.states.get(SWITCH).state == "on"
    await hass.services.async_call(
        "switch", "turn_off", {"entity_id": SWITCH}, blocking=True
    )
    assert patched_cloud.push == 0
    assert hass.states.get(SWITCH).state == "off"
    host = next(c[0] for c in patched_cloud.calls if c[1] == "/v1/push-config")
    assert urlsplit(f"//{host}").hostname == "uac-node-test.cone-x.com"

    # It is known again after a restart, and follows a renewed session.
    saved = await session_store(hass, entry.entry_id).async_load()
    assert saved["session"]["tokens"]["pushEnable"] == 0
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert hass.states.get(SWITCH).state == "off"
    patched_cloud.push = 1
    entry.runtime_data.client._refresh_at = 0
    await poll(hass)
    assert hass.states.get(SWITCH).state == "on"


async def test_account_notifications_unavailable_when_signed_out(hass, patched_cloud):
    await setup(hass)
    patched_cloud.token_number += 1
    await poll(hass)
    assert hass.states.get(SWITCH).state == "unavailable"
