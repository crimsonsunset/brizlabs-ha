"""Async client for the BrizLabs / Rino cloud API."""

from __future__ import annotations

import asyncio
import json
import logging
import uuid
from typing import Any
from urllib.parse import urlencode

try:
    from .codec import asset_ids, data_centers, devices_from_group, encrypt_login_password
    from .const import (
        BANNED_PATH_PART,
        CHANNEL_IDENTIFIER,
        CLIENT_ID_B64,
        CONF_API_URL,
        CONF_APP_ID,
        CONF_AREA_CODE,
        CONF_DATA_CENTER,
        DEFAULT_APP_ID,
        DEFAULT_AREA_CODE,
        DEFAULT_DATA_CENTER,
        PATH_ASSET_TREE,
        PATH_DATA_CENTERS,
        PATH_DEVICE_LIST,
        PATH_DP_INFOS,
        PATH_PROPS_ISSUE,
        PATH_TOKEN,
        PROD_BASE,
    )
except ImportError:  # self_check.py loads this file without the HA package
    from codec import asset_ids, data_centers, devices_from_group, encrypt_login_password
    from const import (
        BANNED_PATH_PART,
        CHANNEL_IDENTIFIER,
        CLIENT_ID_B64,
        CONF_API_URL,
        CONF_APP_ID,
        CONF_AREA_CODE,
        CONF_DATA_CENTER,
        DEFAULT_APP_ID,
        DEFAULT_AREA_CODE,
        DEFAULT_DATA_CENTER,
        PATH_ASSET_TREE,
        PATH_DATA_CENTERS,
        PATH_DEVICE_LIST,
        PATH_DP_INFOS,
        PATH_PROPS_ISSUE,
        PATH_TOKEN,
        PROD_BASE,
    )

SUCCESS_CODES = {"200", "0"}

_LOGGER = logging.getLogger(__name__)


class BrizlabsError(Exception):
    """Cloud call failed.

    `kind` is `invalid_auth` or `cannot_connect`. Config flow maps those to strings.
    """

    def __init__(self, message: str, *, status: int | None = None, kind: str = "cannot_connect") -> None:
        super().__init__(message)
        self.status = status
        self.kind = kind


class BrizlabsClient:
    """Logged-in Rino cloud session. One instance per config entry."""

    def __init__(
        self,
        username: str,
        password: str,
        *,
        area_code: str = DEFAULT_AREA_CODE,
        app_id: str = DEFAULT_APP_ID,
        data_center: str = DEFAULT_DATA_CENTER,
        base_url: str = PROD_BASE,
        session: Any = None,
    ) -> None:
        self.username = username
        self.password = password
        self.area_code = area_code or DEFAULT_AREA_CODE
        self.app_id = app_id or DEFAULT_APP_ID
        self.data_center = data_center or DEFAULT_DATA_CENTER
        self.base_url = base_url or PROD_BASE
        self._token: str | None = None
        self._login_lock = asyncio.Lock()
        self._session = session
        self._owns_session = session is None

    async def close(self) -> None:
        """Close the aiohttp session when this client created it."""
        if self._owns_session and self._session is not None and not self._session.closed:
            await self._session.close()

    async def _ensure_session(self) -> Any:
        """Open a session on first use."""
        aiohttp = _aiohttp()
        if self._session is None or self._session.closed:
            timeout = aiohttp.ClientTimeout(total=30)
            self._session = aiohttp.ClientSession(timeout=timeout)
            self._owns_session = True
        return self._session

    def _guard(self, path: str) -> None:
        """Refuse the push-config endpoint before any socket opens."""
        if BANNED_PATH_PART.lower() in path.lower():
            raise BrizlabsError(f"refusing {BANNED_PATH_PART}", kind="cannot_connect")

    def _headers(self, *, content_type: str | None) -> dict[str, str]:
        """Headers the Android client sends. A fresh request id every call."""
        headers = {
            "User-Agent": "okhttp/4.10.0",
            "channel_identifier": CHANNEL_IDENTIFIER,
            "client_id": CLIENT_ID_B64,
            "encrypt_type": "AES/ECB/PKCS5Padding",
            "os_name": "android",
            "package_name": "com.smart.rinoiot",
            "language": "en",
            "version": "1.6.6",
            "devid": "brizlabs-ha",
            "ua": "cmlvZmV8Zm9sZHwxMHwxOTY4fDIxODQ",
            "rn_core_version": "0.72.0",
            "timezone": "America/Denver",
            "cetus_request_id": str(uuid.uuid4()),
            CONF_APP_ID: self.app_id,
            "data_center_code": self.data_center,
        }
        if content_type:
            headers["Content-Type"] = content_type
        if self._token:
            headers["Authorization"] = f"Bearer {self._token}"
        return headers

    async def _request(
        self,
        path: str,
        *,
        json_body: dict[str, Any] | None = None,
        form: dict[str, str] | None = None,
        retry_auth: bool = True,
    ) -> Any:
        """POST `path` and return the parsed JSON body.

        HTTP 401, or a JSON `code` of 401, logs in once and retries.
        """
        self._guard(path)
        session = await self._ensure_session()
        url = self.base_url.rstrip("/") + "/" + path.lstrip("/")
        content_type = None
        data = None
        if form is not None:
            content_type = "application/x-www-form-urlencoded"
            data = urlencode(form)
        headers = self._headers(content_type=content_type)
        rejected_token = self._token
        try:
            async with session.post(url, headers=headers, data=data, json=json_body) as response:
                text = await response.text()
                status = response.status
        except asyncio.CancelledError:
            raise
        except asyncio.TimeoutError as err:
            raise BrizlabsError("request timed out", kind="cannot_connect") from err
        except _aiohttp().ClientError as err:
            raise BrizlabsError(str(err), kind="cannot_connect") from err

        if status == 401 and retry_auth:
            await self.login(force=True, rejected_token=rejected_token)
            return await self._request(path, json_body=json_body, form=form, retry_auth=False)

        if status >= 400:
            kind = "invalid_auth" if status in (401, 403) else "cannot_connect"
            raise BrizlabsError(f"HTTP {status} {path}", status=status, kind=kind)

        try:
            payload = _loads(text)
        except ValueError as err:
            raise BrizlabsError(f"non-JSON from {path}", kind="cannot_connect") from err

        if isinstance(payload, dict) and str(payload.get("code")) == "401" and retry_auth:
            await self.login(force=True, rejected_token=rejected_token)
            return await self._request(path, json_body=json_body, form=form, retry_auth=False)
        return payload

    async def login(self, *, force: bool = False, rejected_token: str | None = None) -> str:
        """Password grant. Stores the access token on this client.

        Concurrent callers share one login. After a 401, `rejected_token` lets a
        waiter reuse a token another caller already refreshed.
        """
        async with self._login_lock:
            if rejected_token is not None and self._token and self._token != rejected_token:
                return self._token
            if self._token and not force:
                return self._token
            form = {
                "username": self.username,
                "password": encrypt_login_password(self.password),
                "area_code": self.area_code,
                "grant_type": "password",
                "app_id": self.app_id,
            }
            self._token = None
            payload = await self._request(PATH_TOKEN, form=form, retry_auth=False)
            token = _access_token(payload)
            if not token:
                message = "login rejected"
                if isinstance(payload, dict):
                    message = str(payload.get("message") or payload.get("msg") or message)
                raise BrizlabsError(message, kind=_login_failure_kind(payload))
            self._token = token
            return token

    async def async_data_centers(self) -> list[dict[str, str]]:
        """Regions the cloud offers, before login. Empty when the call fails."""
        try:
            payload = await self._request(PATH_DATA_CENTERS, json_body={}, retry_auth=False)
            return data_centers(_data(payload))
        except BrizlabsError:
            return []

    async def async_list_devices(self) -> list[dict[str, Any]]:
        """Log in if needed, then return every device on the account."""
        if not self._token:
            await self.login()
        tree = _data(await self._request(PATH_ASSET_TREE, json_body={}))
        ids = asset_ids(tree)
        if not ids:
            return []
        group = _data(await self._request(PATH_DEVICE_LIST, json_body={"assetIds": ids}))
        return devices_from_group(group)

    async def async_get_dps(self, device_id: str) -> dict[str, Any]:
        """Return `{dp key: value}` for one device."""
        if not self._token:
            await self.login()
        path = PATH_DP_INFOS.format(device_id=device_id)
        rows = _data(await self._request(path, json_body={}))
        dps: dict[str, Any] = {}
        if not isinstance(rows, list):
            return dps
        for row in rows:
            if isinstance(row, dict) and row.get("key") is not None:
                dps[str(row["key"])] = row.get("value")
        _LOGGER.debug("getDpInfos %s -> %s", device_id, dps)
        return dps

    async def async_props_issue(self, device_id: str, data: dict[str, Any]) -> None:
        """Send one or more DP writes. Raises when the cloud rejects them."""
        if not self._token:
            await self.login()
        body = {"deviceId": str(device_id), "data": data}
        payload = await self._request(PATH_PROPS_ISSUE, json_body=body)
        _LOGGER.debug("propsIssue %s -> %s", body, payload)
        _data(payload)


def region_kwargs(data: Any) -> dict[str, str]:
    """Client region args from a config entry's data. Entries made before regions default to US."""
    return {
        "area_code": str(data.get(CONF_AREA_CODE) or DEFAULT_AREA_CODE),
        "app_id": str(data.get(CONF_APP_ID) or DEFAULT_APP_ID),
        "data_center": str(data.get(CONF_DATA_CENTER) or DEFAULT_DATA_CENTER),
        "base_url": str(data.get(CONF_API_URL) or PROD_BASE),
    }


def _aiohttp() -> Any:
    """Import aiohttp when a request actually runs. The self-check does not need it."""
    import aiohttp

    return aiohttp


def _loads(text: str) -> Any:
    """Parse JSON. aiohttp's response.json() hides the body on failure."""
    return json.loads(text)


def _login_failure_kind(payload: Any) -> str:
    """Map a token response without an access token to invalid_auth vs cannot_connect."""
    if not isinstance(payload, dict):
        return "cannot_connect"
    code = payload.get("code")
    if code is not None and str(code) not in SUCCESS_CODES:
        return "invalid_auth" if str(code) in {"401", "403"} else "cannot_connect"
    return "invalid_auth"


def _access_token(payload: Any) -> str | None:
    """Pull `access_token` from either the wrapper or a bare oauth body."""
    if not isinstance(payload, dict):
        return None
    data = payload.get("data")
    if isinstance(data, dict) and data.get("access_token"):
        return str(data["access_token"])
    if payload.get("access_token"):
        return str(payload["access_token"])
    return None


def _data(payload: Any) -> Any:
    """Return `data` when `code` is success. Login does not use this."""
    if not isinstance(payload, dict):
        raise BrizlabsError("cloud response was not an object", kind="cannot_connect")
    code = payload.get("code")
    if code is not None and str(code) not in SUCCESS_CODES:
        message = payload.get("message") or payload.get("msg") or code
        kind = "invalid_auth" if str(code) in {"401", "403"} else "cannot_connect"
        raise BrizlabsError(str(message), kind=kind)
    return payload.get("data")
