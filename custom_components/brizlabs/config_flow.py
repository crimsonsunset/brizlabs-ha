"""Config flow for BrizLabs."""

from __future__ import annotations

import logging
from typing import Any

import voluptuous as vol
from homeassistant.config_entries import ConfigFlow
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME

from .api import BrizlabsClient, BrizlabsError, region_kwargs
from .const import (
    CONF_API_URL,
    CONF_APP_ID,
    CONF_AREA_CODE,
    CONF_DATA_CENTER,
    DEFAULT_APP_ID,
    DEFAULT_AREA_CODE,
    DEFAULT_DATA_CENTER,
    DOMAIN,
    PROD_BASE,
)

_LOGGER = logging.getLogger(__name__)

US_REGION = {"code": DEFAULT_DATA_CENTER, "app_id": DEFAULT_APP_ID, "base": PROD_BASE}


class BrizlabsConfigFlow(ConfigFlow, domain=DOMAIN):
    """Email, password, and phone country code. Region comes from the cloud's list."""

    VERSION = 1

    def __init__(self) -> None:
        self._regions: list[dict[str, str]] = []

    async def async_step_user(self, user_input: dict[str, Any] | None = None):
        """Validate the account by listing devices, then create the entry."""
        if not self._regions:
            self._regions = await _fetch_regions()
        errors: dict[str, str] = {}
        if user_input is not None:
            email = user_input[CONF_USERNAME].strip()
            await self.async_set_unique_id(email.lower())
            self._abort_if_unique_id_configured()
            region = self._region(user_input.get(CONF_DATA_CENTER))
            data = {
                CONF_USERNAME: email,
                CONF_PASSWORD: user_input[CONF_PASSWORD],
                CONF_AREA_CODE: str(user_input.get(CONF_AREA_CODE) or DEFAULT_AREA_CODE),
                CONF_DATA_CENTER: region["code"],
                CONF_APP_ID: region["app_id"],
                CONF_API_URL: region["base"],
            }
            client = BrizlabsClient(email, data[CONF_PASSWORD], **region_kwargs(data))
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
                    return self.async_create_entry(title=email, data=data)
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
                **region_kwargs(entry.data),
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

    def _region(self, code: str | None) -> dict[str, str]:
        """The picked region, the only one offered, or US when the list is empty."""
        for region in self._regions:
            if region["code"] == code:
                return region
        return self._regions[0] if self._regions else US_REGION

    def _schema(self) -> vol.Schema:
        """Account fields, plus a region dropdown only when the cloud offers more than one."""
        fields: dict = {
            vol.Required(CONF_USERNAME): str,
            vol.Required(CONF_PASSWORD): str,
            vol.Required(CONF_AREA_CODE, default=DEFAULT_AREA_CODE): str,
        }
        if len(self._regions) > 1:
            codes = [region["code"] for region in self._regions]
            fields[vol.Required(CONF_DATA_CENTER, default=codes[0])] = vol.In(codes)
        return vol.Schema(fields)


async def _fetch_regions() -> list[dict[str, str]]:
    """Ask the cloud which regions exist. Empty on failure, so setup falls back to US."""
    client = BrizlabsClient("", "")
    try:
        return await client.async_data_centers()
    finally:
        await client.close()
