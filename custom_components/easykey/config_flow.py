"""Setup screen for EasyKey."""

from __future__ import annotations

import logging
import uuid
from collections.abc import Mapping
from typing import Any

import voluptuous as vol
from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    BooleanSelector,
    CountrySelector,
    DeviceFilterSelectorConfig,
    DeviceSelector,
    DeviceSelectorConfig,
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)
from homeassistant.helpers.service_info.dhcp import DhcpServiceInfo

from .api import (
    EasyKeyAccountNotFound,
    EasyKeyAuthError,
    EasyKeyClient,
    EasyKeyError,
)
from .const import (
    CONF_ADMIN_ONLY,
    CONF_AGENT_TOKEN,
    CONF_COUNTRY,
    CONF_MANAGE_USERS,
    CONF_PHONES,
    CONF_PIN_USERS,
    CONF_SESSION,
    DOMAIN,
    TITLE,
)

_LOGGER = logging.getLogger(__name__)

EMAIL = TextSelector(
    TextSelectorConfig(type=TextSelectorType.EMAIL, autocomplete="username")
)
PASSWORD = TextSelector(
    TextSelectorConfig(type=TextSelectorType.PASSWORD, autocomplete="current-password")
)
PHONES = DeviceSelector(
    DeviceSelectorConfig(
        filter=DeviceFilterSelectorConfig(integration="mobile_app"), multiple=True
    )
)


class EasyKeyOptionsFlow(OptionsFlow):
    """Asks which phones get the alerts, and who else may use the card fully."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Choose the phones and users."""
        options = self.config_entry.options
        if user_input is not None:
            chosen = {
                name: user_input.get(name, [])
                for name in (CONF_PHONES, CONF_PIN_USERS, CONF_MANAGE_USERS)
            }
            chosen[CONF_ADMIN_ONLY] = user_input.get(CONF_ADMIN_ONLY, True)
            return self.async_create_entry(data={**options, **chosen})
        people = [
            user
            for user in await self.hass.auth.async_get_users()
            if user.is_active and not user.system_generated
        ]
        # Administrators may always do everything, so they cannot be chosen.
        users = [
            SelectOptionDict(value=user.id, label=user.name or "Unnamed user")
            for user in people
            if not user.is_admin
        ]
        fields: dict[vol.Marker, Any] = {
            vol.Optional(CONF_PHONES): PHONES,
            vol.Optional(CONF_ADMIN_ONLY): BooleanSelector(),
        }
        suggested = {
            CONF_PHONES: options.get(CONF_PHONES, []),
            CONF_ADMIN_ONLY: options.get(CONF_ADMIN_ONLY, True),
        }
        known = {user["value"] for user in users}
        selector = SelectSelector(
            SelectSelectorConfig(
                options=users, multiple=True, mode=SelectSelectorMode.LIST
            )
        )
        for name in (CONF_PIN_USERS, CONF_MANAGE_USERS):
            fields[vol.Optional(name)] = selector
            # A deleted user would make the form refuse to save.
            suggested[name] = [u for u in options.get(name, []) if u in known]
        return self.async_show_form(
            step_id="init",
            data_schema=self.add_suggested_values_to_schema(
                vol.Schema(fields), suggested
            ),
            description_placeholders={
                "administrators": ", ".join(
                    user.name or "Unnamed user" for user in people if user.is_admin
                )
            },
        )


class EasyKeyConfigFlow(ConfigFlow, domain=DOMAIN):
    """Asks for the EasyKey account."""

    VERSION = 2

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        """Return the settings screen."""
        return EasyKeyOptionsFlow()

    async def _sign_in(
        self, data: Mapping[str, Any], password: str
    ) -> tuple[dict[str, Any], str | None]:
        """Return the new session, and an error key if it is not usable."""
        client = EasyKeyClient(
            async_get_clientsession(self.hass),
            data[CONF_USERNAME],
            data[CONF_AGENT_TOKEN],
            data[CONF_COUNTRY],
        )
        try:
            await client.sign_in(password)
        except EasyKeyAccountNotFound:
            return {}, "account_not_found"
        except EasyKeyAuthError as err:
            _LOGGER.warning("EasyKey refused the sign-in: %s", err)
            return {}, "invalid_auth"
        except EasyKeyError as err:
            _LOGGER.warning("EasyKey setup failed: %s", err)
            return {}, "cannot_connect"
        try:
            locks = await client.get_locks()
        except EasyKeyError as err:
            await self._sign_out(client)
            _LOGGER.warning("EasyKey setup failed: %s", err)
            return {}, "cannot_connect"
        if not locks:
            # This device now holds the only session, so give it back.
            await self._sign_out(client)
            _LOGGER.warning(
                "No direct Wi-Fi lock found; other device types: %s",
                client.other_device_types,
            )
            return {}, "no_locks"
        return client.session, None

    @staticmethod
    async def _sign_out(client: EasyKeyClient) -> None:
        """End a session that is not used, so the phone can sign in again."""
        try:
            await client.sign_out()
        except EasyKeyError as err:
            _LOGGER.warning("EasyKey did not confirm the sign-out: %s", err)

    async def async_step_dhcp(
        self, discovery_info: DhcpServiceInfo
    ) -> ConfigFlowResult:
        """Offer the setup when Home Assistant sees a lock on the network."""
        # Which account the lock belongs to is unknown, so any account ends this.
        await self._async_handle_discovery_without_unique_id()
        self.context["title_placeholders"] = {
            "name": f"Door lock ({discovery_info.ip})"
        }
        return await self.async_step_user()

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle the first setup."""
        errors: dict[str, str] = {}
        if user_input is not None:
            username = user_input[CONF_USERNAME].strip().lower()
            await self.async_set_unique_id(username)
            self._abort_if_unique_id_configured()
            data = {
                CONF_USERNAME: username,
                CONF_COUNTRY: user_input[CONF_COUNTRY],
                CONF_AGENT_TOKEN: str(uuid.uuid4()),
            }
            session, error = await self._sign_in(data, user_input[CONF_PASSWORD])
            if error:
                errors["base"] = error
            else:
                return self.async_create_entry(
                    title=TITLE, data={**data, CONF_SESSION: session}
                )

        suggested = user_input or {CONF_COUNTRY: self.hass.config.country}
        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(
                vol.Schema(
                    {
                        vol.Required(CONF_USERNAME): EMAIL,
                        vol.Required(CONF_PASSWORD): PASSWORD,
                        vol.Required(CONF_COUNTRY): CountrySelector(),
                    }
                ),
                {k: v for k, v in suggested.items() if k != CONF_PASSWORD},
            ),
            errors=errors,
        )

    async def async_step_reauth(
        self, entry_data: Mapping[str, Any]
    ) -> ConfigFlowResult:
        """Start again after the session ended."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for the password, which is used once."""
        errors: dict[str, str] = {}
        entry = self._get_reauth_entry()
        if user_input is not None:
            session, error = await self._sign_in(entry.data, user_input[CONF_PASSWORD])
            if error:
                errors["base"] = error
            else:
                result = self.async_update_and_abort(
                    entry, data_updates={CONF_SESSION: session}
                )
                # The update listener does not reload, as changed options need none.
                self.hass.config_entries.async_schedule_reload(entry.entry_id)
                return result
        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=vol.Schema({vol.Required(CONF_PASSWORD): PASSWORD}),
            description_placeholders={"username": entry.data[CONF_USERNAME]},
            errors=errors,
        )
