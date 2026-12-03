"""Poll BrizLabs devices on a fixed interval."""

from __future__ import annotations

from datetime import timedelta
import logging
from typing import Any

from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import BrizlabsClient, BrizlabsError
from .const import DOMAIN, POLL_INTERVAL_SECONDS

_LOGGER = logging.getLogger(__name__)


class BrizlabsCoordinator(DataUpdateCoordinator[dict[str, dict[str, Any]]]):
    """`data` is `{device_id: {"info": device, "dps": {key: value}}}`."""

    def __init__(self, hass, client: BrizlabsClient) -> None:
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=timedelta(seconds=POLL_INTERVAL_SECONDS),
        )
        self.client = client

    async def _async_update_data(self) -> dict[str, dict[str, Any]]:
        """Refresh the device list and each device's DP snapshot."""
        try:
            devices = await self.client.async_list_devices()
        except BrizlabsError as err:
            if err.kind == "invalid_auth":
                raise ConfigEntryAuthFailed(str(err)) from err
            raise UpdateFailed(str(err)) from err

        snapshot: dict[str, dict[str, Any]] = {}
        for device in devices:
            device_id = str(device["id"])
            try:
                dps = await self.client.async_get_dps(device_id)
            except BrizlabsError as err:
                if err.kind == "invalid_auth":
                    raise ConfigEntryAuthFailed(str(err)) from err
                _LOGGER.warning("DP poll failed for %s: %s", device_id, err)
                previous = (self.data or {}).get(device_id, {})
                snapshot[device_id] = {
                    "info": device,
                    "dps": previous.get("dps") or {},
                    "dp_poll_ok": False,
                }
                continue
            snapshot[device_id] = {"info": device, "dps": dps, "dp_poll_ok": True}
        return snapshot
