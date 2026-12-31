"""Client for the EasyKey cloud. It cannot lock, unlock or add keys."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import time
from dataclasses import dataclass, field
from datetime import UTC, datetime, tzinfo
from typing import Any
from urllib.parse import urlsplit

import aiohttp
from homeassistant.util import dt as dt_util
from nacl.public import Box, PrivateKey, PublicKey
from nacl.utils import random as random_bytes

from .const import (
    EVENTS,
    INSIDE_METHODS,
    KEY_EVENTS,
    KEY_TYPES,
    LOG_PAGE,
    MESSAGES,
    METHODS,
    ONLINE,
    OTHER_EVENT,
    SHARE_STATUSES,
    UNLOCKED,
    WIFI_LOCK,
)

PORTAL_URL = "https://uac-portal.cone-x.com/api"
CLOUD_DOMAIN = "cone-x.com"
# The app's default, for when the cloud names no server for messages.
INBOX_URL = "https://emc.cone-x.com/api"
APP_VERSION = "3.9.26041304"
AGENT_NAME = "Home Assistant"
TIMEOUT = aiohttp.ClientTimeout(total=20)
AUTH_CODES = {401, 403, 1009, 1100, 1101}
NOT_RENEWED = 1009
# The app adds these when it renews the session, and only then.
PHONE = {"system": "14", "devbrand": "google", "devmodel": "Pixel 8"}
TOKEN_MARGIN = 1800
KEY_KINDS: dict[int | None, str] = {code: kind for kind, code in KEY_TYPES.items()}
SCHEDULES: dict[int | None, str] = {2: "weekly", 3: "period"}
COERCION_BY_EMAIL = 1
COERCION_BY_PHONE = 2
VOICES = {0: "silent", 1: "low"}


class EasyKeyError(Exception):
    """The cloud could not be reached or gave an unusable answer."""


class EasyKeyAuthError(EasyKeyError):
    """The account or password was refused."""


class EasyKeyAccountNotFound(EasyKeyAuthError):
    """No EasyKey account exists for this email."""


class EasyKeyNotRenewed(EasyKeyError):
    """The cloud did not renew the session, but did not end it either."""


class EasyKeySessionLost(EasyKeyError):
    """The session ended, normally because another device signed in.

    EasyKey keeps one session per account, so signing in again would sign that
    device out. The caller decides when to do that.
    """


@dataclass(slots=True)
class Lock:
    """A direct Wi-Fi lock and the servers that hold its data."""

    device_id: str
    name: str
    shared: bool
    gateway_url: str
    lock_url: str
    inbox_url: str = INBOX_URL
    account_inbox_url: str | None = None
    # Not the opposite of shared: neither is set when the cloud does not say.
    owned: bool = False
    owner: str | None = None

    @property
    def access(self) -> str | None:
        """Return what the account is to this lock, if the cloud said."""
        return "owner" if self.owned else "guest" if self.shared else None


@dataclass(slots=True)
class Share:
    """Another account that the owner gave access to a lock."""

    user_id: str
    account: str
    name: str | None
    status: str
    # Without the lock server's own record, the app says "Removed by host".
    complete: bool


@dataclass(slots=True)
class LockStatus:
    """Live state of a lock."""

    online_status: int | None
    lock_status: int | None

    @property
    def online(self) -> bool:
        """Return whether the cloud can currently see the lock."""
        return self.online_status == ONLINE

    @property
    def unlocked(self) -> bool | None:
        """Return the bolt state, or None if the cloud does not know it."""
        if not self.online or self.lock_status is None:
            return None
        return self.lock_status == UNLOCKED


@dataclass(slots=True)
class Activity:
    """One entry of the lock's activity log."""

    event: str
    time: datetime | None
    method: str | None
    name: str | None
    key_type: str | None = None
    key_number: int | None = None
    record: tuple[int | None, ...] = field(default=(), repr=False)

    @property
    def direction(self) -> str | None:
        """Return whether someone came in or went out, going by the method."""
        if self.event != "unlocked" or self.method is None:
            return None
        return "out" if self.method in INSIDE_METHODS else "in"


@dataclass(slots=True)
class Message:
    """A notification that the cloud keeps in the app's inbox."""

    kind: str
    time: datetime | None
    title: str | None
    text: str | None


@dataclass(slots=True)
class Key:
    """A fingerprint, card, PIN or face known to the lock, without its secret."""

    kind: str
    number: int
    name: str | None
    schedule: str
    start: str | None = None
    end: str | None = None
    last_used: str | None = None


@dataclass(slots=True)
class CoercionAlert:
    """A key that alerts a contact when it opens the lock."""

    alert_id: str
    kind: str
    number: int
    account: str
    name: str
    address: str = field(default="", repr=False)
    country_code: str | None = None


@dataclass(slots=True)
class Firmware:
    """The newest firmware for the lock and for its Wi-Fi part."""

    lock: str | None = None
    wifi: str | None = None
    notes_url: str | None = None


@dataclass(slots=True)
class LockDetails:
    """Slow-changing data of a lock."""

    battery: int | None = None
    model: str | None = None
    firmware: str | None = None
    hardware: str | None = None
    wifi_firmware: str | None = None
    wifi_hardware: str | None = None
    wifi_model: str | None = None
    wifi_id: str | None = field(default=None, repr=False)
    update_model: str | None = None
    signal: int | None = None
    voice: str | None = None
    language: str | None = None
    network: str | None = None
    defence_mode: bool | None = None
    auto_lock: bool | None = None
    inside_deadlock: bool | None = None
    security_mode: bool | None = None
    push_notifications: bool | None = None
    coercion_alert: bool | None = None
    keys: list[Key] | None = None
    record_id: str | None = field(default=None, repr=False)
    time_zone: tzinfo | None = None
    abilities: dict[str, bool] | None = None


def joined(lock: str | None, wifi: str | None) -> str | None:
    """Write the versions of the lock and its Wi-Fi part as the app does."""
    return " - ".join(part for part in (lock, wifi) if part) or None


def software_version(details: LockDetails) -> str | None:
    """Return the installed firmware."""
    return joined(details.firmware, details.wifi_firmware)


def sign(path: str, body: bytes, token: str, timestamp_ms: int) -> str:
    """Build the X-UAC-Signature header."""
    canonical = f"POST\n{path}\n{hashlib.sha256(body).hexdigest()}\n"
    digest = hashlib.sha256(canonical.encode()).hexdigest()
    message = f"HMAC-SHA256\n{timestamp_ms}\n{digest}"
    mac = hmac.new(token.encode(), message.encode(), hashlib.sha256).digest()
    signature = base64.urlsafe_b64encode(mac).decode().rstrip("=")
    return f"UAC1-HMAC-SHA256;{timestamp_ms};{signature}"


def encrypt_password(
    password: str, client_secret: str, server_public: str
) -> tuple[str, str]:
    """Return the boxed password and its nonce, both base64."""
    box = Box(
        PrivateKey(base64.b64decode(client_secret)),
        PublicKey(base64.b64decode(server_public)),
    )
    nonce = random_bytes(Box.NONCE_SIZE)
    ciphertext = box.encrypt(password.encode(), nonce).ciphertext
    return base64.b64encode(ciphertext).decode(), base64.b64encode(nonce).decode()


def trusted_url(url: Any, fallback: str | None = None) -> str:
    """Accept only HTTPS servers of the EasyKey cloud, as they receive tokens."""
    if isinstance(url, str):
        parts = urlsplit(url)
        host = parts.hostname or ""
        if (
            parts.scheme == "https"
            and host.endswith(f".{CLOUD_DOMAIN}")
            # Either would swallow the path that is added, and so change the call.
            and "?" not in url
            and "#" not in url
            and parts.username is None
        ):
            return url.rstrip("/")
    if fallback is not None:
        return fallback
    raise EasyKeyError("The cloud returned an unexpected server address")


def local_time(seconds: Any, zone: tzinfo | None) -> datetime | None:
    """Convert a log time, which counts seconds on the lock's local clock."""
    if zone is None or not isinstance(seconds, int) or seconds <= 0:
        return None
    try:
        return datetime.fromtimestamp(seconds, UTC).replace(tzinfo=zone)
    except (ValueError, OverflowError, OSError):
        return None


def _message_time(item: dict[str, Any], zone: tzinfo | None) -> datetime | None:
    """Read the time of a message the way the app does."""
    try:
        if not item.get("did"):
            return datetime.fromtimestamp(int(item["cts"]) / 1000, zone or UTC)
        if local := _as_int(item.get("localtime")):
            return local_time(local // 1000, zone)
        written = datetime.strptime(str(item["ctime"]), "%Y%m%d%H%M%S")
        return written.replace(tzinfo=zone or UTC)
    except (KeyError, TypeError, ValueError, OverflowError, OSError):
        return None


def _as_int(value: Any) -> int | None:
    try:
        return int(value)
    except (TypeError, ValueError, OverflowError):
        return None


def _as_bool(value: Any) -> bool | None:
    number = _as_int(value)
    return None if number is None else number > 0


def _items(value: Any) -> list[dict[str, Any]]:
    return [i for i in value if isinstance(i, dict)] if isinstance(value, list) else []


def _mapping(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _newer(version: Any, installed: str | None) -> str | None:
    """Return the version if it is newer than the installed one."""
    # Versions are zero-padded, and the app compares them as text too.
    return version if str(version or "") > str(installed or "") else None


def _target(lock: Lock, details: LockDetails) -> dict[str, Any]:
    return {"did": details.record_id, "deviceid": lock.device_id}


def _firmware_parts(
    lock: Lock,
    details: LockDetails,
    lock_version: str | None,
    wifi_version: str | None,
) -> list[dict[str, Any]]:
    """Describe the lock and its Wi-Fi part, leaving out one without a version."""
    return [
        {"deviceId": device_id, "type": WIFI_LOCK, "mode": model, "version": version}
        for device_id, model, version in (
            (lock.device_id, details.update_model, lock_version),
            (details.wifi_id, details.wifi_model, wifi_version),
        )
        if device_id and version
    ]


def _parse_key(item: dict[str, Any], zone: tzinfo | None) -> Key | None:
    kind = KEY_KINDS.get(_as_int(item.get("type")))
    number = _as_int(item.get("index"))
    if kind is None or number is None:
        return None
    schedule = SCHEDULES.get(_as_int(item.get("scheduletype")), "always")
    key = Key(kind, number, item.get("name") or None, schedule)
    if schedule == "weekly":
        key.start, key.end = item.get("start"), item.get("end")
    elif schedule == "period":
        start = local_time(_as_int(item.get("start")), zone)
        end = local_time(_as_int(item.get("end")), zone)
        key.start = start.isoformat() if start else None
        key.end = end.isoformat() if end else None
    return key


class EasyKeyClient:
    """Signs in to one EasyKey account and reads its Wi-Fi locks."""

    def __init__(
        self,
        session: aiohttp.ClientSession,
        username: str,
        agent_token: str,
        country: str,
    ) -> None:
        """Store the account; nothing is sent until the first call."""
        self._session = session
        self._username = username.strip().lower()
        self._agent = {
            "agentName": AGENT_NAME,
            "agentToken": agent_token,
            "osName": "android",
        }
        self._country = country
        self._uac_url: str | None = None
        self._sdc_url: str | None = None
        self._tokens: dict[str, Any] = {}
        self._refresh_at: float | None = None
        self.other_device_types: list[int] = []
        # The account's devices of every kind, once the cloud has listed them.
        self.own_devices: int | None = None
        self.guest_devices: int | None = None

    @property
    def session(self) -> dict[str, Any]:
        """Return the session, so that a restart does not need a new sign-in."""
        return {
            "uac_url": self._uac_url,
            "sdc_url": self._sdc_url,
            "tokens": self._tokens,
            "refresh_at": self._refresh_at,
        }

    @property
    def account_notifications(self) -> bool | None:
        """Return the account's notification switch, sent only with a session."""
        return _as_bool(self._tokens.get("pushEnable"))

    def restore_session(self, session: dict[str, Any]) -> None:
        """Continue a session returned by the session property."""
        self._uac_url = session["uac_url"]
        self._sdc_url = session["sdc_url"]
        self._tokens = session["tokens"]
        self._refresh_at = session["refresh_at"]

    async def _post(self, base_url: str, path: str, data: Any, *, signed: bool) -> Any:
        url = f"{base_url}{path}"
        body = json.dumps(
            {
                "meta": {
                    "account": self._username,
                    "devtype": "Android",
                    "version": APP_VERSION,
                    "locale": "en_US",
                    "localtz": 288,
                    "appVendorCode": "PHL",
                    "crCode": self._country,
                    "ctCode": "",
                    "appName": "easykey",
                    "x-agent-token": self._agent["agentToken"],
                    **(PHONE if path == "/v1/refresh-token" else {}),
                },
                "data": data,
            },
            separators=(",", ":"),
        ).encode()
        headers = {"Content-Type": "application/json"}
        if signed:
            headers["Authorization"] = f"Bearer {self._tokens['accessToken']}"
            headers["X-UAC-Signature"] = sign(
                urlsplit(url).path,
                body,
                self._tokens["signToken"],
                int(time.time() * 1000),
            )
        try:
            async with self._session.post(
                url,
                data=body,
                headers=headers,
                timeout=TIMEOUT,
                allow_redirects=False,
            ) as response:
                http_status = response.status
                raw = await response.read()
        except (aiohttp.ClientError, TimeoutError) as err:
            raise EasyKeyError(f"{path}: {type(err).__name__}") from err

        needs_session = signed or path == "/v1/refresh-token"
        if needs_session and http_status in (401, 403):
            raise EasyKeySessionLost(f"{path}: HTTP {http_status}")
        try:
            answer = json.loads(raw)
        except ValueError as err:
            raise EasyKeyError(f"{path}: HTTP {http_status}, not JSON") from err
        if not isinstance(answer, dict):
            raise EasyKeyError(f"{path}: unexpected answer")
        if str(answer.get("status")).lower() == "ok":
            return answer.get("result")

        code = _as_int(answer.get("code"))
        message = f"{path}: code {code} (HTTP {http_status})"
        if path == "/v1/refresh-token" and code == NOT_RENEWED:
            raise EasyKeyNotRenewed(message)
        if code in AUTH_CODES and (signed or path == "/v1/refresh-token"):
            raise EasyKeySessionLost(message)
        refused = code is not None and code > 0 and http_status < 500
        if path == "/v1/refresh-token" and refused and http_status != 429:
            # Like the app, which signs out on any code but NOT_RENEWED.
            raise EasyKeySessionLost(message)
        if path == "/v1/signin" and http_status < 500:
            raise EasyKeyAuthError(message)
        raise EasyKeyError(message)

    async def sign_in(self, password: str) -> None:
        """Find the account's region and sign in; the password is not kept."""
        node = _mapping(
            await self._post(
                PORTAL_URL,
                "/v1/account-node-query",
                {
                    "accountType": "email",
                    "username": self._username,
                    "crCode": self._country,
                    "ctCode": "",
                },
                signed=False,
            )
        )
        if _as_int(node.get("accountExisted")) != 1:
            raise EasyKeyAccountNotFound("No EasyKey account for this email")
        self._uac_url = trusted_url(node.get("uacNodeUrl"))
        self._sdc_url = trusted_url(node.get("sdcUrl"))

        challenge = _mapping(
            await self._post(
                self._uac_url,
                "/v3/outer-challenge",
                {"username": self._username, "action": "signin", **self._agent},
                signed=False,
            )
        )
        try:
            encrypted, nonce = encrypt_password(
                password, challenge["clientSecretKey"], challenge["serverPubKey"]
            )
        except (KeyError, TypeError, ValueError) as err:
            raise EasyKeyError("Unusable sign-in challenge") from err
        self._store_tokens(
            await self._post(
                self._uac_url,
                "/v1/signin",
                {
                    "username": self._username,
                    "password": encrypted,
                    "nonce": nonce,
                    **self._agent,
                    "grantType": "password",
                    "scope": "all",
                },
                signed=False,
            )
        )

    async def sign_out(self) -> None:
        """End the session; it is forgotten here even if the cloud fails."""
        tokens, self._tokens = self._tokens, {}
        if not tokens or self._uac_url is None:
            return
        # Not /v3/logout or /v1/fast-logout: those delete the account.
        await self._post(
            self._uac_url,
            "/v3/signout",
            {**self._agent, "refreshToken": tokens.get("refreshToken")},
            signed=False,
        )

    def _store_tokens(self, result: Any) -> None:
        tokens = _mapping(result)
        if not tokens.get("accessToken") or not tokens.get("signToken"):
            raise EasyKeyError("The cloud returned no session")
        if "pushEnable" in self._tokens:
            tokens = {"pushEnable": self._tokens["pushEnable"], **tokens}
        self._tokens = tokens
        # The cloud sends a lifetime in seconds, not a date.
        lifetime = _as_int(tokens.get("accessExpiresIn"))
        self._refresh_at = (
            None
            if lifetime is None
            else time.time() + max(lifetime - TOKEN_MARGIN, lifetime / 2)
        )

    async def _ensure_session(self) -> None:
        if not self._tokens or self._uac_url is None:
            raise EasyKeySessionLost("Not signed in")
        if self._refresh_at is None or time.time() < self._refresh_at:
            return
        try:
            tokens = await self._post(
                self._uac_url,
                "/v1/refresh-token",
                {
                    **self._agent,
                    "accessToken": self._tokens["accessToken"],
                    "refreshToken": self._tokens.get("refreshToken"),
                },
                signed=False,
            )
        except EasyKeyNotRenewed:
            # The app carries on with the old tokens; the next call shows if they work.
            return
        self._store_tokens(tokens)

    async def _call(self, base_url: str, path: str, data: Any) -> Any:
        await self._ensure_session()
        return await self._post(base_url, path, data, signed=True)

    async def get_locks(self) -> list[Lock]:
        """Return the account's direct Wi-Fi locks."""
        await self._ensure_session()
        assert self._uac_url is not None and self._sdc_url is not None
        result = _mapping(await self._call(self._uac_url, "/v3/device-list", None))
        devices = _items(result.get("conDevices"))
        general = {d.get("deviceId"): d for d in _items(result.get("devGenerals"))}
        kinds = [_as_int(d.get("conType")) for d in devices if d.get("deviceId")]
        self.own_devices, self.guest_devices = kinds.count(0), kinds.count(1)
        self.other_device_types = sorted(
            {
                kind
                for d in devices
                if (kind := _as_int(d.get("deviceType"))) not in (None, WIFI_LOCK)
            }
        )
        locks = [
            d
            for d in devices
            if _as_int(d.get("deviceType")) == WIFI_LOCK and d.get("deviceId")
        ]
        if not locks:
            return []

        startup = _mapping(
            await self._post(
                self._sdc_url,
                "/v1/app-startup",
                {"appVendorCode": "PHL"},
                signed=False,
            )
        )
        region = _mapping(startup.get("appConfig"))
        found = [
            await self._resolve_lock(d, general.get(d["deviceId"], {}), region)
            for d in locks
        ]
        for lock in found:
            try:
                lock.owner = await self.get_owner(lock)
            except EasyKeySessionLost:
                raise
            except EasyKeyError:
                # The lock works without it.
                continue
        return found

    async def _resolve_lock(
        self, device: dict[str, Any], general: dict[str, Any], region: dict[str, Any]
    ) -> Lock:
        """Find the servers for a lock, which can differ from the account's."""
        assert self._sdc_url is not None
        device_id = device["deviceId"]
        try:
            context = json.loads(str(general.get("context")).replace("\\", ""))
        except ValueError:
            context = {}
        config_url = trusted_url(
            _mapping(_mapping(context).get("config")).get("appSdcUrl"), self._sdc_url
        )
        answer = _mapping(
            await self._call(
                config_url,
                "/v1/dev-config",
                {"devices": [{"deviceId": device_id, "deviceType": WIFI_LOCK}]},
            )
        )
        config = next(
            (
                d
                for d in _items(answer.get("devices"))
                if d.get("deviceId") == device_id
            ),
            {},
        )
        # "2" is the Bluetooth lock type; its server also holds Wi-Fi lock records.
        lock_url = _mapping(config.get("subDevConfigs")).get("2.appGatewayUrl")
        return Lock(
            device_id=device_id,
            name=device.get("aliasName") or "EasyKey lock",
            shared=_as_int(device.get("conType")) == 1,
            owned=_as_int(device.get("conType")) == 0,
            gateway_url=trusted_url(
                config.get("gatewayUrl") or region.get("gatewayUrl")
            ),
            lock_url=trusted_url(lock_url or region.get("lockUrl")),
            inbox_url=trusted_url(
                config.get("emcUrl") or region.get("defaultEmcUrl"), INBOX_URL
            ),
            account_inbox_url=trusted_url(region.get("emcPortalUrl"), "") or None,
        )

    @property
    def username(self) -> str:
        """Return the account's email."""
        return self._username

    async def _uac(self, path: str, data: Any) -> Any:
        await self._ensure_session()
        assert self._uac_url is not None
        return await self._post(self._uac_url, path, data, signed=True)

    async def get_owner(self, lock: Lock) -> str | None:
        """Return the owner's account, if the cloud tells."""
        if lock.owned:
            return self._username
        for item in _items(await self._uac("/v1/share-receiving-info", {})):
            if item.get("deviceId") == lock.device_id and item.get("senderName"):
                return str(item["senderName"])
        return None

    async def _share_records(self, lock: Lock, details: LockDetails) -> set[str]:
        """Return the users that the lock's server lets in."""
        result = await self._call(
            lock.lock_url, "/v2/dev/shareinfo", _target(lock, details)
        )
        if not isinstance(result, list):
            raise EasyKeyError("/v2/dev/shareinfo: unexpected answer")
        return {str(i["userid"]) for i in _items(result) if i.get("userid")}

    async def get_shares(self, lock: Lock, details: LockDetails) -> list[Share]:
        """Return the accounts the owner invited to the lock."""
        result = await self._uac("/v1/share-sending-info", {})
        if not isinstance(result, list):
            raise EasyKeyError("/v1/share-sending-info: unexpected answer")
        records = await self._share_records(lock, details)
        return [
            Share(
                user_id=str(item["receiverUid"]),
                account=str(item.get("receiverName") or ""),
                name=item.get("member") or None,
                status=SHARE_STATUSES.get(_as_int(item.get("sendStatus")), "unknown"),
                complete=str(item["receiverUid"]) in records,
            )
            for item in _items(result)
            if item.get("deviceId") == lock.device_id and item.get("receiverUid")
        ]

    async def _access_now(self, lock: Lock) -> int | None:
        """Ask the cloud again, as the lock can have changed hands since the start."""
        result = _mapping(await self._uac("/v3/device-list", None))
        if not isinstance(result.get("conDevices"), list):
            raise EasyKeyError("/v3/device-list: unexpected answer")
        for device in _items(result["conDevices"]):
            if device.get("deviceId") == lock.device_id:
                return _as_int(device.get("conType"))
        return None

    async def _require_owner(self, lock: Lock) -> None:
        if not lock.owned or await self._access_now(lock) != 0:
            raise EasyKeyError("Only the owner can share the lock")

    async def leave_lock(self, lock: Lock) -> None:
        """Give up this account's own access to a lock that is shared with it."""
        if not lock.shared or await self._access_now(lock) != 1:
            raise EasyKeyError("Only a guest can leave a shared lock")
        data = {"deviceId": lock.device_id}
        for item in _items(await self._uac("/v1/share-receiving-info", {})):
            if item.get("deviceId") == lock.device_id and item.get("senderUid"):
                data["senderUid"] = item["senderUid"]
                break
        await self._uac("/v1/delete-sharing", data)
        if await self._access_now(lock) is not None:
            raise EasyKeyError("The cloud still lists the lock")

    async def share_lock(
        self, lock: Lock, details: LockDetails, email: str, name: str
    ) -> None:
        """Invite an account, or finish an invitation that was left half done."""
        await self._require_owner(lock)
        shares = await self.get_shares(lock, details)
        share = next(
            (
                s
                for s in shares
                if s.account.lower() == email and s.status in ("waiting", "accepted")
            ),
            None,
        )
        if share:
            user_id, name = share.user_id, share.name or name
        else:
            node = _mapping(
                await self._post(
                    PORTAL_URL,
                    "/v1/account-node-query",
                    {
                        "accountType": "email",
                        "username": email,
                        "crCode": self._country,
                        "ctCode": "",
                    },
                    signed=False,
                )
            )
            if _as_int(node.get("accountExisted")) != 1:
                raise EasyKeyAccountNotFound("No EasyKey account uses this email")
            invitation = _mapping(
                await self._uac(
                    "/v1/add-share-entry",
                    {
                        "receiverName": email,
                        "receiverType": "email",
                        "deviceId": lock.device_id,
                        "member": name,
                        "ext": {"deviceType": WIFI_LOCK},
                    },
                )
            )
            user_id = str(invitation.get("receiverUid") or "")
            if not user_id:
                raise EasyKeyError("The cloud did not confirm the invitation")
        if user_id in await self._share_records(lock, details):
            return
        # The app leaves this out for Wi-Fi locks, which breaks its own invitation.
        await self._call(
            lock.lock_url,
            "/v2/dev/share",
            {
                **_target(lock, details),
                "userid": user_id,
                "personname": name,
                "devname": lock.name,
                "devalias": lock.device_id,
                "type": 1,
                "week": [0] * 7,
                "start": "",
                "end": "",
            },
        )

    async def unshare_lock(
        self, lock: Lock, details: LockDetails, account: str
    ) -> bool:
        """Take an account's access away; False if it had none."""
        await self._require_owner(lock)
        shares = await self.get_shares(lock, details)
        users = {s.user_id for s in shares if s.account.lower() == account}
        records = await self._share_records(lock, details)
        for user_id in sorted(users):
            # The invitation goes last: while it is listed, this can be tried again.
            if user_id in records:
                await self._call(
                    lock.lock_url,
                    "/v2/share/delete",
                    {**_target(lock, details), "userid": user_id},
                )
            await self._uac(
                "/v1/del-share-entry",
                {"receiverUid": user_id, "deviceId": lock.device_id},
            )
        if users and any(
            s.user_id in users and (s.complete or s.status in ("waiting", "accepted"))
            for s in await self.get_shares(lock, details)
        ):
            raise EasyKeyError("The cloud still lists this person")
        return bool(users)

    async def get_status(self, lock: Lock) -> LockStatus:
        """Return the live state of a lock."""
        result = _mapping(
            await self._call(
                lock.gateway_url,
                "/v2/devstatus",
                {"devs": [{"deviceId": lock.device_id, "deviceType": WIFI_LOCK}]},
            )
        )
        for device in _items(result.get("value")):
            if device.get("deviceId") == lock.device_id:
                return LockStatus(
                    online_status=_as_int(device.get("onlineStatus")),
                    lock_status=_as_int(device.get("lockStatus")),
                )
        raise EasyKeyError("The cloud returned no status for the lock")

    async def get_details(self, lock: Lock) -> LockDetails:
        """Return battery, settings and keys of a lock."""
        result = await self._call(
            lock.lock_url,
            "/v3/dev/detail",
            {"devs": [{"deviceid": lock.device_id, "isshare": int(lock.shared)}]},
        )
        device = next(
            (d for d in _items(result) if d.get("deviceid") == lock.device_id), None
        )
        if device is None:
            raise EasyKeyError("The cloud returned no details for the lock")
        extra = _mapping(device.get("extend"))
        battery = _as_int(extra.get("battery"))
        inside_lock = _as_int(extra.get("insidelock"))
        zone_name = extra.get("timezone")
        zone = (
            await dt_util.async_get_time_zone(zone_name)
            if isinstance(zone_name, str)
            else None
        )
        network = _mapping(device.get("networkConfig"))
        signal = _as_int(network.get("wifiSignal"))
        voice = _as_int(extra.get("voice"))
        return LockDetails(
            battery=battery if battery is not None and 0 < battery <= 100 else None,
            model=device.get("mode") or None,
            firmware=extra.get("fwversion") or extra.get("softversion") or None,
            hardware=extra.get("hardversion") or None,
            wifi_firmware=extra.get("wfwversion") or None,
            wifi_hardware=extra.get("whardversion") or None,
            wifi_model=extra.get("wmode") or None,
            wifi_id=extra.get("wsn") or None,
            update_model=device.get("umode") or device.get("mode") or None,
            network=network.get("ssid") or None,
            # The app also treats zero and above as no reading.
            signal=signal if signal is not None and signal < 0 else None,
            voice=None if voice is None else VOICES.get(voice, "high"),
            language=extra.get("language") or None,
            defence_mode=_as_bool(extra.get("leavemode")),
            auto_lock=_as_bool(extra.get("autolock")),
            # This one is stored inverted.
            inside_deadlock=None if inside_lock is None else inside_lock == 0,
            security_mode=_as_bool(extra.get("safemode")),
            push_notifications=_as_bool(extra.get("pushenable")),
            # The cloud leaves this out until it is first set; the app shows off.
            coercion_alert=_as_bool(extra.get("hijack", 0)) if extra else None,
            keys=(
                [
                    key
                    for item in _items(extra["keys"])
                    if (key := _parse_key(item, zone)) is not None
                ]
                if isinstance(extra.get("keys"), list)
                else None
            ),
            record_id=device.get("_id"),
            time_zone=zone,
            abilities={
                name: _as_int(ability.get("enable")) == 1
                for name, ability in _mapping(device.get("ability")).items()
                if isinstance(ability, dict)
            }
            or None,
        )

    async def get_activities(
        self, lock: Lock, details: LockDetails, page: int = 1
    ) -> list[Activity]:
        """Return a page of the activity log, oldest first; page 1 is the latest."""
        result = _mapping(
            await self._call(
                lock.lock_url,
                "/v1/dev/showlog",
                {**_target(lock, details), "limit": LOG_PAGE, "page": page},
            )
        )
        if page == 1 and not isinstance(result.get("logs"), list):
            # Taken for an empty log, it would repeat the latest alerts afterwards.
            raise EasyKeyError("/v1/dev/showlog: unexpected answer")
        names = {(key.kind, key.number): key.name for key in details.keys or []}
        activities = []
        for item in _items(result.get("logs")):
            code = _as_int(item.get("lockevent"))
            seconds = _as_int(item.get("time"))
            method = _as_int(item.get("type"))
            index = _as_int(item.get("index"))
            event = EVENTS.get(code or 0, OTHER_EVENT)
            kind = KEY_KINDS.get(method) if event in KEY_EVENTS else None
            number = index if kind else None
            activities.append(
                Activity(
                    event=event,
                    time=local_time(seconds, details.time_zone),
                    method=METHODS.get(method) if event == "unlocked" else None,
                    # The log often leaves the name out.
                    name=item.get("name") or names.get((kind, number)),
                    key_type=kind,
                    key_number=number,
                    record=(seconds, code, method, index),
                )
            )
        # The cloud lists the newest first; keep its order within one second.
        activities.reverse()
        return sorted(activities, key=lambda a: a.record[0] or 0)

    async def get_messages(
        self,
        lock: Lock,
        details: LockDetails,
        *,
        account: bool = False,
        before: str | None = None,
    ) -> tuple[list[Message], str | None]:
        """Return a page of the app's inbox, newest first, and where the next starts."""
        url = lock.account_inbox_url if account else lock.inbox_url
        if url is None:
            raise EasyKeyError("The cloud named no server for account messages")
        zone = UTC if account else details.time_zone or UTC
        # The app keeps the day of the first page, and moves only the time back.
        day, _, last = (before or f"{datetime.now(zone):%Y%m%d}").partition("-")
        data = {"cdate": day, "limit": LOG_PAGE}
        if last:
            data["ctime"] = last
        if not account:
            data["deviceId"] = lock.device_id
        path = "/v1/list-user-eventmsg" if account else f"/v1/{WIFI_LOCK}/alarms-list"
        await self._ensure_session()
        try:
            result = _mapping(await self._post(url, path, data, signed=True))
        except EasyKeySessionLost as err:
            # Another server than the lock's: let the next poll tell if it is true.
            raise EasyKeyError(str(err)) from err
        items = _items(result.get("alarms"))
        messages = [
            Message(
                kind=MESSAGES.get(str(item.get("emType")), OTHER_EVENT),
                time=_message_time(item, details.time_zone),
                title=item.get("title") or None,
                text=item.get("body") or None,
            )
            for item in items
        ]
        tail = result.get("ctime")
        more = len(items) >= LOG_PAGE and tail and str(tail) != last
        return messages, f"{day}-{tail}" if more else None

    async def set_account_notifications(self, enabled: bool) -> None:
        """Turn the app's notifications on or off for the whole account."""
        if self._uac_url is None:
            raise EasyKeySessionLost("Not signed in")
        await self._call(self._uac_url, "/v1/push-config", {"pushEnable": int(enabled)})
        # A new object, or the change would look saved already.
        self._tokens = {**self._tokens, "pushEnable": int(enabled)}

    async def rename_lock(self, lock: Lock, name: str) -> None:
        """Rename the lock in the EasyKey account."""
        await self._ensure_session()
        assert self._uac_url is not None
        await self._call(
            self._uac_url,
            "/v3/change-alias-name",
            {"deviceId": lock.device_id, "name": name},
        )

    async def rename_key(
        self, lock: Lock, details: LockDetails, kind: str, number: int, name: str
    ) -> None:
        """Rename a key. The key itself is only on the lock."""
        key = {"index": number, "type": KEY_TYPES[kind], "name": name}
        await self._call(
            lock.lock_url,
            "/v2/dev/keyname",
            {**_target(lock, details), "devs": [key]},
        )

    async def create_temporary_pin(self, lock: Lock, details: LockDetails) -> str:
        """Return a PIN that opens the lock for 30 minutes."""
        result = _mapping(
            await self._call(lock.lock_url, "/v1/dev/rpassword", _target(lock, details))
        )
        if not (pin := result.get("rpassword")):
            raise EasyKeyError("The cloud returned no temporary PIN")
        return str(pin)

    async def set_option(
        self, lock: Lock, details: LockDetails, option: str, enabled: bool
    ) -> None:
        """Change a setting that the cloud keeps, not the lock."""
        await self._call(
            lock.lock_url,
            "/v3/dev/postinfo",
            {**_target(lock, details), option: int(enabled)},
        )

    async def get_firmware(self, lock: Lock, details: LockDetails) -> Firmware:
        """Ask for the newest firmware; this installs nothing."""
        parts = _firmware_parts(lock, details, details.firmware, details.wifi_firmware)
        result = _mapping(
            await self._call(lock.gateway_url, "/v1/query-fw", {"devices": parts})
        )
        offers = {d.get("deviceId"): d for d in _items(result.get("devices"))}
        newest = Firmware(details.firmware, details.wifi_firmware)
        for name, device_id, installed in (
            ("lock", lock.device_id, details.firmware),
            ("wifi", details.wifi_id, details.wifi_firmware),
        ):
            offer = offers.get(device_id) if installed else None
            if offer and (version := _newer(offer.get("version"), installed)):
                setattr(newest, name, version)
                newest.notes_url = newest.notes_url or offer.get("releaseNoteUrl")
        return newest

    @staticmethod
    def still_newer(firmware: Firmware, details: LockDetails) -> Firmware:
        """Return the offer without the parts the lock has caught up with."""
        return Firmware(
            _newer(firmware.lock, details.firmware) or details.firmware,
            _newer(firmware.wifi, details.wifi_firmware) or details.wifi_firmware,
            firmware.notes_url,
        )

    async def install_firmware(
        self, lock: Lock, details: LockDetails, firmware: Firmware
    ) -> None:
        """Ask the cloud to update the lock, which happens some time later."""
        parts = _firmware_parts(
            lock,
            details,
            _newer(firmware.lock, details.firmware),
            _newer(firmware.wifi, details.wifi_firmware),
        )
        if not parts:
            raise EasyKeyError("There is no newer firmware")
        result = _mapping(
            await self._call(
                lock.gateway_url,
                "/v2/upgrade-confirm",
                {"deviceId": lock.device_id, "type": WIFI_LOCK, "devices": parts},
            )
        )
        if result.get("success") is False:
            raise EasyKeyError("The cloud refused the update")

    async def get_coercion_alerts(
        self, lock: Lock, details: LockDetails
    ) -> list[CoercionAlert]:
        """Return the keys that send a coercion alert."""
        result = _mapping(
            await self._call(lock.lock_url, "/v1/hijack/list", _target(lock, details))
        )
        return [
            CoercionAlert(
                alert_id=item["_id"],
                kind=KEY_KINDS[kind],
                number=number,
                account=item.get("account") or "",
                name=item.get("name") or "",
                address=item.get("address") or "",
                country_code=(
                    str(item.get("prefix") or "")
                    if _as_int(item.get("mode")) == COERCION_BY_PHONE
                    else None
                ),
            )
            for item in _items(result.get("hijack"))
            if item.get("_id")
            and (kind := _as_int(item.get("type"))) in KEY_KINDS
            and (number := _as_int(item.get("index"))) is not None
        ]

    async def set_coercion_alert(
        self,
        lock: Lock,
        details: LockDetails,
        kind: str,
        number: int,
        contact: dict[str, str],
    ) -> None:
        """Make a key alert an EasyKey account, by its email or phone number."""
        phone = contact.get("phone")
        values = {
            "mode": COERCION_BY_PHONE if phone else COERCION_BY_EMAIL,
            "prefix": contact["country_code"] if phone else "",
            "account": phone or contact["email"],
            "name": contact.get("name", ""),
            "address": contact.get("address", ""),
        }
        for alert in await self.get_coercion_alerts(lock, details):
            if (alert.kind, alert.number) == (kind, number):
                path, target = "/v1/hijack/update", {"hid": alert.alert_id}
                break
        else:
            path = "/v1/hijack/create"
            key = {"type": KEY_TYPES[kind], "index": number}
            target = {**_target(lock, details), "keys": [key]}
        await self._call(lock.lock_url, path, {**target, **values})

    async def remove_coercion_alert(
        self, lock: Lock, details: LockDetails, kind: str, number: int
    ) -> bool:
        """Turn a coercion key back into a normal one; False if it was not one."""
        for alert in await self.get_coercion_alerts(lock, details):
            if (alert.kind, alert.number) == (kind, number):
                await self._call(
                    lock.lock_url, "/v1/hijack/delete", {"hid": alert.alert_id}
                )
                return True
        return False
