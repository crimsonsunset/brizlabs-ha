"""Shared entity base for one BrizLabs device DP."""

from __future__ import annotations

from typing import Any

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import BrizlabsCoordinator


class BrizlabsEntity(CoordinatorEntity[BrizlabsCoordinator]):
    """One DP on one cloud device."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: BrizlabsCoordinator, device_id: str, dp_key: str, name: str | None) -> None:
        super().__init__(coordinator)
        self._device_id = device_id
        self._dp_key = dp_key
        self._attr_unique_id = f"{device_id}_{dp_key}"
        self._attr_name = name

    @property
    def device_info(self) -> DeviceInfo:
        """Group every DP for this cloud device onto one HA device."""
        info = self._bucket().get("info") or {}
        return DeviceInfo(
            identifiers={(DOMAIN, self._device_id)},
            name=info.get("name") or "BrizLabs",
            manufacturer="BrizLabs",
            model=info.get("productId"),
        )

    @property
    def available(self) -> bool:
        """The device is in the latest poll with a successful DP read."""
        bucket = self._bucket()
        if not bucket:
            return False
        if bucket.get("dp_poll_ok") is False:
            return False
        if self._dp_key != "light" and self._dp_key not in (bucket.get("dps") or {}):
            return False
        return super().available and self._device_id in (self.coordinator.data or {})

    def dp(self, key: str | None = None) -> Any:
        """Current value for this entity's DP, or `key` when given."""
        dps = self._bucket().get("dps") or {}
        return dps.get(self._dp_key if key is None else key)

    async def async_issue(self, data: dict[str, Any]) -> None:
        """Write DPs, remember them for state the cloud never echoes, and refresh."""
        await self.coordinator.client.async_props_issue(self._device_id, data)
        self.coordinator.remember_write(self._device_id, data)
        await self.coordinator.async_request_refresh()

    def _bucket(self) -> dict[str, Any]:
        """This device's slice of coordinator data."""
        return (self.coordinator.data or {}).get(self._device_id) or {}


def async_add_per_device(coordinator: BrizlabsCoordinator, async_add_entities, factory) -> None:
    """Add entities for devices that show up now or on a later poll.

    `factory(device_id, dps)` returns entities. A device with an empty DP
    snapshot is retried on the next poll instead of being skipped forever.
    """
    seen: set[str] = set()

    def _sync() -> None:
        fresh = []
        for device_id, bucket in (coordinator.data or {}).items():
            if device_id in seen:
                continue
            made = factory(device_id, bucket.get("dps") or {})
            if not made:
                continue
            seen.add(device_id)
            fresh.extend(made)
        if fresh:
            async_add_entities(fresh)

    coordinator.async_add_listener(_sync)
    _sync()
