"""Users who are not administrators, but may use more of the card."""

import pytest
from homeassistant.core import Context
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr

from custom_components.easykey.const import DOMAIN

from .test_features import call, setup

PIN = ("create_temporary_pin", {}, True)
MANAGE = ("rename_key", {"key_type": "fingerprint", "number": 1, "name": "Me"}, False)


@pytest.fixture
async def member(hass):
    # Home Assistant makes the first user the owner, who may do everything.
    await hass.auth.async_create_user("Owner")
    group = await hass.auth.async_get_group("system-users")
    return await hass.auth.async_create_user("Member", group_ids=[group.id])


async def save(hass, entry, **fields):
    flow = await hass.config_entries.options.async_init(entry.entry_id)
    await hass.config_entries.options.async_configure(flow["flow_id"], fields)
    await hass.async_block_till_done()


def shown(flow):
    return {
        str(field): field.description["suggested_value"]
        for field in flow["data_schema"].schema
    }


async def attempt(hass, user, action):
    name, data, response = action
    await call(hass, name, response=response, context=Context(user_id=user.id), **data)


@pytest.mark.parametrize(
    ("field", "allowed", "refused"),
    [("pin_users", PIN, MANAGE), ("manage_users", MANAGE, PIN)],
)
async def test_each_list_allows_its_own_part(
    hass, patched_cloud, member, field, allowed, refused
):
    entry = await setup(hass)
    for action in (allowed, refused):
        with pytest.raises(HomeAssistantError, match="not allowed"):
            await attempt(hass, member, action)
    await save(hass, entry, **{field: [member.id]})
    await attempt(hass, member, allowed)
    with pytest.raises(HomeAssistantError, match="not allowed"):
        await attempt(hass, member, refused)
    await save(hass, entry)
    with pytest.raises(HomeAssistantError, match="not allowed"):
        await attempt(hass, member, allowed)


async def test_inactive_and_deleted_users_are_refused(hass, patched_cloud, member):
    entry = await setup(hass)
    await save(hass, entry, pin_users=[member.id])
    await hass.auth.async_update_user(member, is_active=False)
    with pytest.raises(HomeAssistantError, match="not allowed"):
        await attempt(hass, member, ("choose_people", {"ignored_keys": []}, False))
    with pytest.raises(HomeAssistantError, match="not allowed"):
        await attempt(hass, member, PIN)
    await hass.auth.async_remove_user(member)
    with pytest.raises(HomeAssistantError, match="not allowed"):
        await attempt(hass, member, PIN)


async def test_form_lists_only_other_users(
    hass, patched_cloud, member, hass_admin_user
):
    entry = await setup(hass)
    hass.config_entries.async_update_entry(
        entry, options={"alerts": {}, "pin_users": [member.id, "deleted"]}
    )
    flow = await hass.config_entries.options.async_init(entry.entry_id)
    assert shown(flow) == {
        "phones": [],
        "admin_only": True,
        "pin_users": [member.id],
        "manage_users": [],
    }
    options = flow["data_schema"].schema["pin_users"].config["options"]
    assert options == [{"value": member.id, "label": "Member"}]
    await hass.config_entries.options.async_configure(flow["flow_id"], shown(flow))
    assert entry.options == {"alerts": {}, **shown(flow)}

    await hass.auth.async_remove_user(member)
    flow = await hass.config_entries.options.async_init(entry.entry_id)
    assert shown(flow)["pin_users"] == []
    assert flow["data_schema"].schema["pin_users"].config["options"] == []
    assert "Owner" in flow["description_placeholders"]["administrators"]
    result = await hass.config_entries.options.async_configure(
        flow["flow_id"], shown(flow)
    )
    assert result["type"] == "create_entry"


async def test_card_asks_what_its_user_may_do(
    hass, patched_cloud, hass_ws_client, hass_admin_user, hass_read_only_access_token
):
    entry = await setup(hass)
    device = dr.async_get(hass).async_get_device_by_identifier(
        (DOMAIN, "TESTLOCK0001"), entry.entry_id
    )

    async def ask(client, device_id=device.id):
        await client.send_json_auto_id(
            {"type": "easykey/permissions", "device_id": device_id}
        )
        return await client.receive_json()

    admin = await hass_ws_client(hass)
    assert (await ask(admin))["result"] == {"pin": True, "manage": True}
    assert (await ask(admin, "other"))["error"]["code"] == "not_found"

    other = await hass_ws_client(hass, hass_read_only_access_token)
    assert (await ask(other))["result"] == {"pin": False, "manage": False}
    token = hass.auth.async_validate_access_token(hass_read_only_access_token)
    hass.config_entries.async_update_entry(
        entry, options={"pin_users": [token.user.id]}
    )
    assert (await ask(other))["result"] == {"pin": True, "manage": False}


async def test_integration_can_be_open_to_every_user(
    hass, patched_cloud, member, hass_ws_client, hass_read_only_access_token
):
    entry = await setup(hass)
    await save(hass, entry, admin_only=False)
    for action in (PIN, MANAGE, ("choose_people", {"ignored_keys": []}, False)):
        await attempt(hass, member, action)

    # The card keeps to its lists.
    device = dr.async_get(hass).async_get_device_by_identifier(
        (DOMAIN, "TESTLOCK0001"), entry.entry_id
    )
    client = await hass_ws_client(hass, hass_read_only_access_token)
    await client.send_json_auto_id(
        {"type": "easykey/permissions", "device_id": device.id}
    )
    assert (await client.receive_json())["result"] == {"pin": False, "manage": False}

    await save(hass, entry, admin_only=True)
    with pytest.raises(HomeAssistantError, match="not allowed"):
        await attempt(hass, member, PIN)
