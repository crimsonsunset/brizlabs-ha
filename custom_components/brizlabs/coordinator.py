"""Poll BrizLabs devices on a fixed interval."""

from __future__ import annotations

from datetime import timedelta
import logging
from typing import Any

from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import BrizlabsClient, BrizlabsError
from .codec import merge_written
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
        self._cloud_dps: dict[str, dict[str, Any]] = {}
        # ponytail: in memory only, so brightness/colour read as cloud defaults after an HA restart until the next write. Upgrade: RestoreEntity on the light.
        self._written: dict[str, dict[str, tuple[Any, Any]]] = {}

    def remember_write(self, device_id: str, data: dict[str, Any]) -> None:
        """Record DPs HA just wrote, with the cloud value each had at write time."""
        cloud = self._cloud_dps.get(device_id, {})
        bucket = self._written.setdefault(device_id, {})
        for key, value in data.items():
            bucket[key] = (value, cloud.get(key))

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
            self._cloud_dps[device_id] = dps
            merged = merge_written(dps, self._written.get(device_id, {}))
            snapshot[device_id] = {"info": device, "dps": merged, "dp_poll_ok": True}
        return snapshot
