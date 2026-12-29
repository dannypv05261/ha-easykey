"""Client behaviour against the fake cloud."""

import base64
import hashlib
import hmac
import json
import sys
import threading
from zoneinfo import ZoneInfo

import aiohttp
import pytest

from custom_components.easykey import api

from .conftest import PASSWORD


async def get_locks(client):
    await client.sign_in(PASSWORD)
    return await client.get_locks()


def test_signature_layout():
    body = b'{"a":1}'
    canonical = "POST\n/api/v1/x\n" + hashlib.sha256(body).hexdigest() + "\n"
    message = (
        "HMAC-SHA256\n1700000000000\n" + hashlib.sha256(canonical.encode()).hexdigest()
    )
    mac = hmac.digest(b"token", message.encode(), "sha256")
    scheme, stamp, value = api.sign("/api/v1/x", body, "token", 1700000000000).split(
        ";"
    )
    assert (scheme, stamp) == ("UAC1-HMAC-SHA256", "1700000000000")
    assert "=" not in value
    assert base64.urlsafe_b64decode(value + "=") == mac


async def test_reads_lock(client, cloud):
    (lock,) = await get_locks(client)
    assert (lock.name, lock.shared) == ("Front door", True)
    assert lock.gateway_url == "https://hub-gw-test.cone-x.com/api"
    assert lock.lock_url == "https://lock-gw-test.cone-x.com/api"
    assert ("sdc-dev.cone-x.com", "/v1/dev-config") in [c[:2] for c in cloud.calls]

    status = await client.get_status(lock)
    assert status.online and status.unlocked is False
    cloud.status["lockStatus"] = 1
    assert (await client.get_status(lock)).unlocked is True

    details = await client.get_details(lock)
    assert (details.battery, details.model, details.firmware) == (
        80,
        "TEST-MODEL",
        "V1.0",
    )
    activity = (await client.get_activities(lock, details))[-1]
    assert (activity.event, activity.method, activity.name) == (
        "unlocked",
        "fingerprint",
        "Tester",
    )
    # The log counts local seconds: 1766620800 reads 2025-12-25 00:00 on the lock.
    assert activity.time.isoformat() == "2025-12-25T00:00:00+08:00"


@pytest.mark.parametrize(
    "change", [{"onlineStatus": 1}, {"onlineStatus": 3}, {"lockStatus": None}]
)
async def test_uncertain_state_is_never_reported_as_locked(client, cloud, change):
    (lock,) = await get_locks(client)
    cloud.status.update(change)
    assert (await client.get_status(lock)).unlocked is None


async def test_wrong_password(cloud):
    client = api.EasyKeyClient(cloud, "a@example.invalid", "agent", "SG")
    with pytest.raises(api.EasyKeyAuthError):
        await client.sign_in("wrong")


async def test_only_an_explicit_sign_in_signs_in(client, cloud):
    with pytest.raises(api.EasyKeySessionLost):
        await client.get_locks()
    assert cloud.calls == []


async def test_unrenewed_session_carries_on(client, cloud):
    (lock,) = await get_locks(client)
    client._refresh_at = 0
    cloud.fail["/v1/refresh-token"] = (200, {"status": "error", "code": 1009})
    assert (await client.get_status(lock)).online
    cloud.token_number += 1
    with pytest.raises(api.EasyKeySessionLost):
        await client.get_status(lock)


async def test_unknown_account_sends_no_password(client, cloud):
    cloud.exists = 0
    with pytest.raises(api.EasyKeyAccountNotFound):
        await get_locks(client)
    assert "/v1/signin" not in [c[1] for c in cloud.calls]


async def test_untrusted_server_never_gets_the_token(client, cloud):
    cloud.gateway = "https://cone-x.com.example.net/api"
    with pytest.raises(api.EasyKeyError):
        await get_locks(client)


async def test_expiring_token_is_refreshed(client, cloud):
    (lock,) = await get_locks(client)
    await client.get_status(lock)
    assert "/v1/refresh-token" not in [c[1] for c in cloud.calls]
    client._refresh_at = 0
    await client.get_status(lock)
    await client.get_status(lock)
    paths = [c[1] for c in cloud.calls]
    assert (paths.count("/v1/refresh-token"), paths.count("/v1/signin")) == (1, 1)


async def test_displaced_session_does_not_sign_in_again(client, cloud):
    (lock,) = await get_locks(client)
    cloud.token_number += 1
    with pytest.raises(api.EasyKeySessionLost):
        await client.get_status(lock)
    cloud.fail["/v1/refresh-token"] = (200, {"status": "error", "code": 1100})
    client._refresh_at = 0
    with pytest.raises(api.EasyKeySessionLost):
        await client.get_status(lock)
    assert [c[1] for c in cloud.calls].count("/v1/signin") == 1


async def test_refused_renewal_ends_the_session(client, cloud):
    (lock,) = await get_locks(client)
    client._refresh_at = 0
    cloud.fail["/v1/refresh-token"] = (200, {"status": "error", "code": 1011})
    with pytest.raises(api.EasyKeySessionLost):
        await client.get_status(lock)


@pytest.mark.parametrize(
    "answer",
    [(429, {"status": "error", "code": 429}), (200, {"status": "error"})],
)
async def test_passing_fault_while_renewing_keeps_the_session(client, cloud, answer):
    (lock,) = await get_locks(client)
    client._refresh_at = 0
    cloud.fail["/v1/refresh-token"] = answer
    with pytest.raises(api.EasyKeyError) as caught:
        await client.get_status(lock)
    assert not isinstance(caught.value, api.EasyKeySessionLost)
    cloud.fail.clear()
    assert (await client.get_status(lock)).online


@pytest.mark.parametrize(
    "url",
    [
        "https://a.cone-x.com/api/v3/logout?x=",
        "https://a.cone-x.com/api/v3/logout?",
        "https://a.cone-x.com/api/v3/logout#",
        "https://me@a.cone-x.com/api",
        "http://a.cone-x.com/api",
        "https://cone-x.com.example/api",
    ],
)
def test_server_address_cannot_change_the_call(url):
    with pytest.raises(api.EasyKeyError):
        api.trusted_url(url)
    assert api.trusted_url("https://a.cone-x.com/other/") == (
        "https://a.cone-x.com/other"
    )


@pytest.mark.parametrize("seconds", [10**18, 1_800_000_000_000])
def test_impossible_log_time(seconds):
    assert api.local_time(seconds, ZoneInfo("Asia/Singapore")) is None


async def test_time_zone_is_read_off_the_event_loop(client, cloud):
    (lock,) = await get_locks(client)
    threads = []
    watching = True

    def hook(event, args):
        if watching and event == "open" and str(args[0]).endswith("Chatham"):
            threads.append(threading.get_ident())

    sys.addaudithook(hook)  # It cannot be removed, only told to stop.
    cloud.extend["timezone"] = "Pacific/Chatham"
    ZoneInfo.clear_cache()
    try:
        details = await client.get_details(lock)
        await client.get_activities(lock, details)
        await client.get_messages(lock, details)
        await client.get_messages(lock, details, account=True)
    finally:
        watching = False
    assert threads
    assert threading.get_ident() not in threads
    assert str(details.time_zone) == "Pacific/Chatham"


@pytest.mark.parametrize("zone", [None, "", 8, "No/Where", "../UTC"])
async def test_unusable_time_zone(client, cloud, zone):
    (lock,) = await get_locks(client)
    cloud.extend["timezone"] = zone
    cloud.messages["account"] = [
        {"emType": "90020", "cts": 1766620800000, "ctime": "1"}
    ]
    details = await client.get_details(lock)
    assert details.time_zone is None
    assert all(a.time is None for a in await client.get_activities(lock, details))
    (message,), _ = await client.get_messages(lock, details, account=True)
    assert message.time.isoformat() == "2025-12-25T00:00:00+00:00"


async def test_refresh_outage_keeps_the_session(client, cloud):
    (lock,) = await get_locks(client)
    client._refresh_at = 0
    cloud.fail["/v1/refresh-token"] = (502, b"")
    with pytest.raises(api.EasyKeyError) as caught:
        await client.get_status(lock)
    assert not isinstance(caught.value, api.EasyKeySessionLost)
    cloud.fail.clear()
    assert (await client.get_status(lock)).online


@pytest.mark.parametrize(
    "failure", [aiohttp.ClientConnectionError(), TimeoutError(), (502, b"<html>")]
)
async def test_outage_is_not_an_auth_error(client, cloud, failure):
    cloud.fail["/v1/signin"] = failure
    with pytest.raises(api.EasyKeyError) as caught:
        await get_locks(client)
    assert not isinstance(caught.value, api.EasyKeyAuthError)


async def test_renewal_describes_the_phone_like_the_app(client, cloud, monkeypatch):
    (lock,) = await get_locks(client)
    client._refresh_at = 0
    sent, post = {}, cloud.post

    def record(url, *, data, **kwargs):
        sent[url.rsplit("/", 1)[1]] = json.loads(data)["meta"]
        return post(url, data=data, **kwargs)

    monkeypatch.setattr(cloud, "post", record)
    await client.get_status(lock)
    assert sent["refresh-token"].items() >= api.PHONE.items()
    assert not sent["devstatus"].keys() & api.PHONE.keys()
