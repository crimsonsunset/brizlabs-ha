"""BrizLabs cloud integration."""

from __future__ import annotations

import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME, Platform
from homeassistant.core import HomeAssistant

from .api import BrizlabsClient
from .const import (
    CONF_APP_ID,
    CONF_AREA_CODE,
    CONF_DATA_CENTER,
    DEFAULT_APP_ID,
    DEFAULT_AREA_CODE,
    DEFAULT_DATA_CENTER,
    DOMAIN,
)
from .coordinator import BrizlabsCoordinator

_LOGGER = logging.getLogger(__name__)

PLATFORMS = [
    Platform.LIGHT,
    Platform.SELECT,
    Platform.NUMBER,
    Platform.SWITCH,
    Platform.SENSOR,
]


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Log in, poll once, and forward platforms."""
    client = BrizlabsClient(
        entry.data[CONF_USERNAME],
        entry.data[CONF_PASSWORD],
        area_code=entry.data.get(CONF_AREA_CODE, DEFAULT_AREA_CODE),
        app_id=entry.data.get(CONF_APP_ID, DEFAULT_APP_ID),
        data_center=entry.data.get(CONF_DATA_CENTER, DEFAULT_DATA_CENTER),
    )
    coordinator = BrizlabsCoordinator(hass, client)
    try:
        await coordinator.async_config_entry_first_refresh()
    except Exception:
        await client.close()
        raise
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload platforms and close the cloud session."""
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unloaded:
        coordinator: BrizlabsCoordinator = hass.data[DOMAIN].pop(entry.entry_id)
        await coordinator.client.close()
    return unloaded
