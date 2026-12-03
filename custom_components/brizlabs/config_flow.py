"""Config flow for BrizLabs."""

from __future__ import annotations

import logging
from typing import Any

import voluptuous as vol
from homeassistant.config_entries import ConfigFlow
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME

from .api import BrizlabsClient, BrizlabsError
from .const import (
    CONF_APP_ID,
    CONF_AREA_CODE,
    CONF_DATA_CENTER,
    DEFAULT_APP_ID,
    DEFAULT_AREA_CODE,
    DEFAULT_DATA_CENTER,
    DOMAIN,
)

_LOGGER = logging.getLogger(__name__)


class BrizlabsConfigFlow(ConfigFlow, domain=DOMAIN):
    """Email and password, plus US app id defaults under advanced."""

    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None):
        """Validate the account by listing devices, then create the entry."""
        errors: dict[str, str] = {}
        if user_input is not None:
            email = user_input[CONF_USERNAME].strip()
            await self.async_set_unique_id(email.lower())
            self._abort_if_unique_id_configured()
            client = BrizlabsClient(
                email,
                user_input[CONF_PASSWORD],
                area_code=str(user_input.get(CONF_AREA_CODE) or DEFAULT_AREA_CODE),
                app_id=str(user_input.get(CONF_APP_ID) or DEFAULT_APP_ID),
                data_center=str(user_input.get(CONF_DATA_CENTER) or DEFAULT_DATA_CENTER),
            )
            try:
                devices = await client.async_list_devices()
            except BrizlabsError as err:
                _LOGGER.warning("BrizLabs setup failed: %s", err)
                errors["base"] = err.kind if err.kind in {"invalid_auth", "cannot_connect"} else "unknown"
            except Exception:  # noqa: BLE001 - config flow must surface a form error
                _LOGGER.exception("BrizLabs setup crashed")
                errors["base"] = "unknown"
            else:
                if not devices:
                    errors["base"] = "no_devices"
                else:
                    return self.async_create_entry(
                        title=email,
                        data={
                            CONF_USERNAME: email,
                            CONF_PASSWORD: user_input[CONF_PASSWORD],
                            CONF_AREA_CODE: str(user_input.get(CONF_AREA_CODE) or DEFAULT_AREA_CODE),
                            CONF_APP_ID: str(user_input.get(CONF_APP_ID) or DEFAULT_APP_ID),
                            CONF_DATA_CENTER: str(user_input.get(CONF_DATA_CENTER) or DEFAULT_DATA_CENTER),
                        },
                    )
            finally:
                await client.close()

        return self.async_show_form(step_id="user", data_schema=self._schema(), errors=errors)

    async def async_step_reauth(self, entry_data: dict[str, Any]):
        """Password was rejected. Ask for a new one."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(self, user_input: dict[str, Any] | None = None):
        """Try the new password, then reload the existing entry."""
        errors: dict[str, str] = {}
        entry = self._get_reauth_entry()
        if user_input is not None:
            client = BrizlabsClient(
                entry.data[CONF_USERNAME],
                user_input[CONF_PASSWORD],
                area_code=str(entry.data.get(CONF_AREA_CODE) or DEFAULT_AREA_CODE),
                app_id=str(entry.data.get(CONF_APP_ID) or DEFAULT_APP_ID),
                data_center=str(entry.data.get(CONF_DATA_CENTER) or DEFAULT_DATA_CENTER),
            )
            try:
                await client.login()
            except BrizlabsError as err:
                errors["base"] = err.kind if err.kind in {"invalid_auth", "cannot_connect"} else "unknown"
            except Exception:  # noqa: BLE001 - config flow must surface a form error
                _LOGGER.exception("BrizLabs reauth crashed")
                errors["base"] = "unknown"
            else:
                return self.async_update_reload_and_abort(
                    entry,
                    data_updates={CONF_PASSWORD: user_input[CONF_PASSWORD]},
                )
            finally:
                await client.close()
        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=vol.Schema({vol.Required(CONF_PASSWORD): str}),
            errors=errors,
            description_placeholders={"email": entry.data.get(CONF_USERNAME, "")},
        )

    def _schema(self) -> vol.Schema:
        """Required account fields, plus app id when advanced options are open."""
        fields: dict = {
            vol.Required(CONF_USERNAME): str,
            vol.Required(CONF_PASSWORD): str,
            vol.Required(CONF_AREA_CODE, default=DEFAULT_AREA_CODE): str,
        }
        if self.show_advanced_options:
            fields[vol.Optional(CONF_APP_ID, default=DEFAULT_APP_ID)] = str
            fields[vol.Optional(CONF_DATA_CENTER, default=DEFAULT_DATA_CENTER)] = str
        return vol.Schema(fields)
