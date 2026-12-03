"""BrizLabs cloud integration."""

from __future__ import annotations

import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME, Platform
from homeassistant.core import HomeAssistant

from . import hot_reload
from .api import BrizlabsClient, region_kwargs
from .const import DOMAIN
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
    """Log in, poll once, and forward platforms. Registers `brizlabs.reload_code` for development."""
    hot_reload.async_register(hass)
    client = BrizlabsClient(
        entry.data[CONF_USERNAME],
        entry.data[CONF_PASSWORD],
        **region_kwargs(entry.data),
    )
    coordinator = BrizlabsCoordinator(hass, client)
    try:
        await coordinator.async_config_entry_first_refresh()
    except Exception:
        await client.close()
        raise
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    await hot_reload.async_setup_entry_done(hass)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload platforms and close the cloud session."""
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unloaded:
        coordinator: BrizlabsCoordinator = hass.data[DOMAIN].pop(entry.entry_id)
        await coordinator.client.close()
        hot_reload.unload_entry_done(hass, entry)
    return unloaded
