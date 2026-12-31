"""EasyKey Wi-Fi locks."""

from __future__ import annotations

import hashlib
import logging
from pathlib import Path

from homeassistant.components.frontend import add_extra_js_url, remove_extra_js_url
from homeassistant.components.http import StaticPathConfig
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME, Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.typing import ConfigType

from .alerts import Alerts, alerts_store
from .api import EasyKeyClient, EasyKeyError
from .const import CONF_AGENT_TOKEN, CONF_COUNTRY, DOMAIN, TITLE
from .coordinator import EasyKeyConfigEntry, EasyKeyCoordinator, session_store
from .my_alerts import async_register_my_alerts
from .permissions import async_register_permissions
from .services import async_register
from .support import alerts_on, enable_alerts

_LOGGER = logging.getLogger(__name__)

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)
CARD = Path(__file__).with_name("card.js")
CARD_URL = f"/{DOMAIN}/card.js"
PLATFORMS = [
    Platform.BINARY_SENSOR,
    Platform.BUTTON,
    Platform.EVENT,
    Platform.NUMBER,
    Platform.SENSOR,
    Platform.SWITCH,
    Platform.TIME,
    Platform.UPDATE,
]


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Register the actions and serve the dashboard cards."""
    async_register(hass)
    async_register_permissions(hass)
    async_register_my_alerts(hass)
    await hass.http.async_register_static_paths(
        [StaticPathConfig(CARD_URL, str(CARD), True)]
    )
    return True


async def _card_url(hass: HomeAssistant) -> str:
    # Browsers keep the card for a month, unless its address changes with it.
    content = await hass.async_add_executor_job(CARD.read_bytes)
    return f"{CARD_URL}?v={hashlib.sha256(content).hexdigest()[:12]}"


async def async_migrate_entry(hass: HomeAssistant, entry: EasyKeyConfigEntry) -> bool:
    """Forget the password, and the switch that needed it."""
    if entry.version == 1:
        registry = er.async_get(hass)
        if entity_id := registry.async_get_entity_id(
            Platform.SWITCH, DOMAIN, f"{entry.entry_id}_stay_signed_in"
        ):
            registry.async_remove(entity_id)
        hass.config_entries.async_update_entry(
            entry,
            data={k: v for k, v in entry.data.items() if k != CONF_PASSWORD},
            options={},
            version=2,
        )
    return entry.version == 2


async def async_setup_entry(hass: HomeAssistant, entry: EasyKeyConfigEntry) -> bool:
    """Set up an EasyKey account."""
    client = EasyKeyClient(
        async_get_clientsession(hass),
        entry.data[CONF_USERNAME],
        entry.data[CONF_AGENT_TOKEN],
        entry.data[CONF_COUNTRY],
    )
    if entry.title == entry.data[CONF_USERNAME]:
        # Older versions used the account's email, which Home Assistant logs.
        hass.config_entries.async_update_entry(entry, title=TITLE)
    coordinator = EasyKeyCoordinator(hass, entry, client)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    for device_id in coordinator.data:
        if not alerts_on(entry, device_id):
            enable_alerts(hass, device_id, False, set())
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    # Before the alerts, as their first look at the log can change an option.
    entry.async_on_unload(entry.add_update_listener(_options_changed))
    alerts = Alerts(hass, entry)
    await alerts.async_start()
    entry.async_on_unload(alerts.async_stop)
    add_extra_js_url(hass, await _card_url(hass))
    return True


async def _options_changed(hass: HomeAssistant, entry: EasyKeyConfigEntry) -> None:
    entry.runtime_data.async_update_listeners()


async def async_unload_entry(hass: HomeAssistant, entry: EasyKeyConfigEntry) -> bool:
    """Unload an EasyKey account."""
    if not await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        return False
    if not any(
        other.entry_id != entry.entry_id
        for other in hass.config_entries.async_loaded_entries(DOMAIN)
    ):
        remove_extra_js_url(hass, await _card_url(hass))
    return True


async def async_remove_entry(hass: HomeAssistant, entry: EasyKeyConfigEntry) -> None:
    """End the session, then delete it."""
    store = session_store(hass, entry.entry_id)
    saved = await store.async_load()
    # When paused, the session has ended already.
    if saved and saved["paused_since"] is None:
        # Not /v3/logout or /v1/fast-logout: those delete the account.
        client = EasyKeyClient(
            async_get_clientsession(hass),
            entry.data[CONF_USERNAME],
            entry.data[CONF_AGENT_TOKEN],
            entry.data[CONF_COUNTRY],
        )
        client.restore_session(saved["session"])
        try:
            await client.sign_out()
        except EasyKeyError as err:
            _LOGGER.warning("EasyKey did not confirm the sign-out: %s", err)
    await store.async_remove()
    await alerts_store(hass, entry.entry_id).async_remove()
