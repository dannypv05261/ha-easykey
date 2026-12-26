"""Who may change settings."""

import pytest
from homeassistant.core import Context
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er

from custom_components.easykey.const import DOMAIN

from .test_alerts import clock, phone  # noqa: F401

CHANGES = [
    ("switch", "turn_off", "TESTLOCK0001_ha_alerts", {}),
    ("switch", "turn_on", "TESTLOCK0001_ha_alerts", {}),
    ("switch", "turn_off", "TESTLOCK0001_alert_tamper", {}),
    ("switch", "turn_on", "TESTLOCK0001_alert_all", {}),
    ("switch", "turn_off", "TESTLOCK0001_coercion_alert", {}),
    ("switch", "turn_on", "TESTLOCK0001_push_notifications", {}),
    ("number", "set_value", "TESTLOCK0001_alert_battery_level", {"value": 50}),
    ("time", "set_value", "TESTLOCK0001_alert_quiet_start", {"time": "22:00:00"}),
    ("button", "press", "sign_out", {}),
    ("switch", "turn_off", "account_notifications", {}),
]


@pytest.mark.parametrize(("domain", "action", "key", "data"), CHANGES)
async def test_only_administrators_change_settings(
    hass,
    patched_cloud,
    phone,  # noqa: F811
    hass_admin_user,
    hass_read_only_user,
    domain,
    action,
    key,
    data,
):
    unique_id = key
    if not key.startswith("TESTLOCK"):
        unique_id = f"{phone.entry.entry_id}_{key}"
    entity_id = er.async_get(hass).async_get_entity_id(domain, DOMAIN, unique_id)
    assert entity_id

    async def change(user):
        await hass.services.async_call(
            domain,
            action,
            {"entity_id": entity_id, **data},
            blocking=True,
            context=Context(user_id=user and user.id),
        )
        await hass.async_block_till_done()

    # Read-only users are stopped by Home Assistant; an ordinary one is not.
    user = hass_read_only_user
    user.groups = [await hass.auth.async_get_group("system-users")]
    user.invalidate_cache()
    options, calls = dict(phone.entry.options), len(patched_cloud.calls)
    with pytest.raises(HomeAssistantError, match="not allowed"):
        await change(user)
    assert phone.entry.options == options
    assert len(patched_cloud.calls) == calls
    await change(hass_admin_user)
    hass.config_entries.async_update_entry(
        phone.entry, options={**phone.entry.options, "pin_users": [user.id]}
    )
    with pytest.raises(HomeAssistantError, match="not allowed"):
        await change(user)
    hass.config_entries.async_update_entry(
        phone.entry, options={**phone.entry.options, "manage_users": [user.id]}
    )
    await change(user)


async def test_automations_change_settings(hass, patched_cloud, phone):  # noqa: F811
    entity_id = er.async_get(hass).async_get_entity_id(
        "switch", DOMAIN, "TESTLOCK0001_alert_tamper"
    )
    await hass.services.async_call(
        "switch", "turn_off", {"entity_id": entity_id}, blocking=True, context=Context()
    )
    assert hass.states.get(entity_id).state == "off"
