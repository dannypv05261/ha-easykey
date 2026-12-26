"""Sharing the lock with other EasyKey accounts."""

import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import Context
from homeassistant.exceptions import (
    HomeAssistantError,
    ServiceValidationError,
)

from custom_components.easykey.api import EasyKeyError

from .conftest import EMAIL, LOCK_ID
from .test_features import call
from .test_integration import poll, setup

GUEST = "guest@example.com"
WRITES = {
    "/v1/add-share-entry",
    "/v1/del-share-entry",
    "/v1/delete-sharing",
    "/v2/dev/share",
    "/v2/share/delete",
}


@pytest.fixture
def owner(patched_cloud):
    patched_cloud.shared = 0
    patched_cloud.accounts = {GUEST: "guest-id"}
    return patched_cloud


def writes(cloud):
    return [path for _, path, _ in cloud.calls if path in WRITES]


def invitation(status, *, user="guest-id", account=GUEST, lock=LOCK_ID):
    return {
        "receiverUid": user,
        "receiverName": account,
        "member": "Guest",
        "deviceId": lock,
        "sendStatus": status,
    }


async def invite(hass, email=GUEST, **kwargs):
    await call(hass, "share_lock", email=email, name="Guest", **kwargs)


async def test_share_and_remove(hass, owner):
    await setup(hass)
    empty = {"role": "owner", "owner": EMAIL, "people": []}
    assert await call(hass, "get_sharing", response=True) == empty

    await invite(hass, f" {GUEST.upper()} ")
    person = {
        "name": "Guest",
        "account": GUEST,
        "status": "waiting",
        "complete": True,
    }
    sharing = await call(hass, "get_sharing", response=True)
    assert sharing == {**empty, "people": [person]}
    (record,) = owner.records
    assert record == {
        "did": "record",
        "deviceid": LOCK_ID,
        "userid": "guest-id",
        "personname": "Guest",
        "devname": "Front door",
        "devalias": LOCK_ID,
        "type": 1,
        "week": [0] * 7,
        "start": "",
        "end": "",
    }

    await call(hass, "unshare_lock", account=GUEST)
    assert await call(hass, "get_sharing", response=True) == empty
    assert owner.records == []
    # The invitation goes last, so a failure leaves the person listed.
    assert writes(owner)[-2:] == ["/v2/share/delete", "/v1/del-share-entry"]


async def test_inviting_twice_changes_nothing(hass, owner):
    await setup(hass)
    await invite(hass)
    before = writes(owner)
    await invite(hass)
    assert writes(owner) == before


async def test_half_done_invitation_can_be_finished(hass, owner):
    await setup(hass)
    owner.fail["/v2/dev/share"] = (200, {"status": "error", "code": 5000})
    with pytest.raises(HomeAssistantError, match="5000"):
        await invite(hass)
    (person,) = (await call(hass, "get_sharing", response=True))["people"]
    assert (person["status"], person["complete"]) == ("waiting", False)

    owner.fail.clear()
    owner.invitations[0]["sendStatus"] = 1
    await invite(hass)
    (person,) = (await call(hass, "get_sharing", response=True))["people"]
    assert (person["status"], person["complete"]) == ("accepted", True)
    assert writes(owner).count("/v1/add-share-entry") == 1


async def test_half_done_removal_can_be_repeated(hass, owner):
    await setup(hass)
    await invite(hass)
    owner.fail["/v1/del-share-entry"] = (200, {"status": "error", "code": 5000})
    with pytest.raises(HomeAssistantError, match="5000"):
        await call(hass, "unshare_lock", account=GUEST)
    assert owner.records == []
    assert len((await call(hass, "get_sharing", response=True))["people"]) == 1
    owner.fail.clear()
    await call(hass, "unshare_lock", account=GUEST)
    assert owner.invitations == []


async def test_removal_that_did_nothing_is_reported(hass, owner):
    await setup(hass)
    await invite(hass)
    ignored = (200, {"status": "ok", "result": {}})
    owner.fail = {"/v1/del-share-entry": ignored, "/v2/share/delete": ignored}
    with pytest.raises(HomeAssistantError, match="still lists"):
        await call(hass, "unshare_lock", account=GUEST)


async def test_other_statuses_and_locks(hass, owner):
    owner.invitations = [
        invitation(2, user="a", account="a@example.com"),
        invitation(3, user="b", account="b@example.com"),
        invitation(9, user="c", account="6555501234"),
        invitation(1, user="d", lock="OTHERLOCK"),
    ]
    await setup(hass)
    people = (await call(hass, "get_sharing", response=True))["people"]
    assert [p["status"] for p in people] == ["expired", "left", "unknown"]
    await call(hass, "unshare_lock", account="6555501234")
    assert [i["receiverUid"] for i in owner.invitations] == ["a", "b", "d"]


async def test_refused_people(hass, owner):
    await setup(hass)
    with pytest.raises(HomeAssistantError, match="No EasyKey account uses"):
        await invite(hass, "nobody@example.com")
    with pytest.raises(ServiceValidationError, match="owns the lock"):
        await invite(hass, EMAIL)
    with pytest.raises(ServiceValidationError, match="not shared with"):
        await call(hass, "unshare_lock", account="nobody@example.com")
    assert writes(owner) == []


@pytest.mark.parametrize(("kind", "role"), [(1, "guest"), (None, "unknown")])
async def test_only_the_owner_shares(hass, patched_cloud, kind, role):
    cloud = patched_cloud
    cloud.accounts = {GUEST: "guest-id"}
    cloud.shared = 1
    entry = await setup(hass)
    if kind is None:
        # The cloud did not say, so the account counts as neither.
        entry.runtime_data.data[LOCK_ID].lock.shared = False
    cloud.received = [
        {"deviceId": "OTHERLOCK", "senderName": "other@example.com"},
        {"deviceId": LOCK_ID, "senderName": "owner@example.com"},
    ]
    assert await call(hass, "get_sharing", response=True) == {
        "role": role,
        "owner": "owner@example.com",
        "people": [],
    }
    with pytest.raises(ServiceValidationError, match="not the lock's owner"):
        await invite(hass)
    with pytest.raises(ServiceValidationError, match="not the lock's owner"):
        await call(hass, "unshare_lock", account=GUEST)
    assert writes(cloud) == []


@pytest.mark.parametrize("value", [None, "", 2])
async def test_unclear_ownership_is_not_ownership(client, cloud, value):
    await client.sign_in("made-up-password")
    cloud.shared = value
    (lock,) = await client.get_locks()
    assert (lock.owned, lock.shared) == (False, False)


@pytest.mark.parametrize(
    ("action", "data"),
    [
        ("get_account", {}),
        ("get_sharing", {}),
        ("share_lock", {"email": GUEST, "name": "Guest"}),
        ("unshare_lock", {"account": GUEST}),
        ("leave_lock", {}),
    ],
)
async def test_only_administrators(hass, owner, hass_read_only_user, action, data):
    await setup(hass)
    context = Context(user_id=hass_read_only_user.id)
    with pytest.raises(HomeAssistantError, match="not allowed"):
        await call(
            hass, action, response=action.startswith("get_"), context=context, **data
        )
    assert writes(owner) == []


@pytest.mark.parametrize(("shared", "counts"), [(0, ["1", "0"]), (1, ["0", "1"])])
async def test_device_counts(hass, patched_cloud, shared, counts):
    patched_cloud.shared = shared
    await setup(hass)
    names = [f"sensor.easykey_account_{kind}_devices" for kind in ("my", "guest")]
    assert [hass.states.get(name).state for name in names] == counts
    patched_cloud.token_number += 1
    await poll(hass)
    assert [hass.states.get(name).state for name in names] == ["unavailable"] * 2


@pytest.mark.parametrize("now", [1, None])
async def test_ownership_is_checked_again_before_a_change(hass, owner, now):
    await setup(hass)
    await invite(hass)
    before = writes(owner)
    owner.shared = now
    with pytest.raises(HomeAssistantError, match="Only the owner"):
        await invite(hass)
    with pytest.raises(HomeAssistantError, match="Only the owner"):
        await call(hass, "unshare_lock", account=GUEST)
    assert writes(owner) == before


async def test_client_refuses_a_guest_by_itself(client, cloud):
    cloud.accounts = {GUEST: "guest-id"}
    await client.sign_in("made-up-password")
    (lock,) = await client.get_locks()
    details = await client.get_details(lock)
    assert lock.shared
    with pytest.raises(EasyKeyError, match="Only the owner"):
        await client.share_lock(lock, details, GUEST, "Guest")
    with pytest.raises(EasyKeyError, match="Only the owner"):
        await client.unshare_lock(lock, details, GUEST)
    assert writes(cloud) == []


@pytest.mark.parametrize(
    ("shared", "owner_email", "access"),
    [(0, EMAIL, "owner"), (1, "owner@example.com", "guest")],
)
async def test_owner_and_access_sensors(
    hass, patched_cloud, shared, owner_email, access
):
    patched_cloud.shared = shared
    patched_cloud.received = [{"deviceId": LOCK_ID, "senderName": "owner@example.com"}]
    await setup(hass)
    assert hass.states.get("sensor.front_door_owner").state == owner_email
    assert hass.states.get("sensor.front_door_access").state == access


async def test_owner_that_cannot_be_read(hass, patched_cloud):
    patched_cloud.fail["/v1/share-receiving-info"] = (
        200,
        {"status": "error", "code": 5000},
    )
    await setup(hass)
    assert hass.states.get("sensor.front_door_owner").state == "unknown"
    assert hass.states.get("sensor.front_door_access").state == "guest"


async def test_access_follows_a_new_owner(hass, owner):
    entry = await setup(hass)
    owner.shared = 1
    entry.runtime_data._locks_due = 0
    await poll(hass)
    assert hass.states.get("sensor.front_door_access").state == "guest"


@pytest.fixture
def guest(patched_cloud):
    patched_cloud.received = [
        {"deviceId": "OTHERLOCK", "senderUid": "other-id"},
        {
            "deviceId": LOCK_ID,
            "senderUid": "owner-id",
            "senderName": "owner@example.com",
        },
    ]
    return patched_cloud


async def test_guest_leaves_and_comes_back(hass, guest):
    entry = await setup(hass)
    await call(hass, "leave_lock")
    assert writes(guest) == ["/v1/delete-sharing"]
    assert entry.state is ConfigEntryState.SETUP_RETRY
    assert not hass.config_entries.flow.async_progress()

    guest.left = False
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert hass.states.get("sensor.front_door_access").state == "guest"


async def test_owner_cannot_leave(hass, owner):
    await setup(hass)
    with pytest.raises(ServiceValidationError, match="not a guest"):
        await call(hass, "leave_lock")
    assert writes(owner) == []


async def test_guest_that_became_the_owner_cannot_leave(hass, guest):
    await setup(hass)
    guest.shared = 0
    with pytest.raises(HomeAssistantError, match="Only a guest"):
        await call(hass, "leave_lock")
    assert writes(guest) == []


async def test_leaving_that_did_nothing_is_reported(hass, guest):
    entry = await setup(hass)
    guest.fail["/v1/delete-sharing"] = (200, {"status": "ok", "result": {}})
    with pytest.raises(HomeAssistantError, match="still lists"):
        await call(hass, "leave_lock")
    assert entry.state is ConfigEntryState.LOADED


async def test_account_is_told_while_signed_out(hass, patched_cloud):
    await setup(hass)
    patched_cloud.token_number += 1
    await poll(hass)
    assert await call(hass, "get_account", response=True) == {"account": EMAIL}
