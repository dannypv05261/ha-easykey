"""A fake EasyKey cloud. All identifiers and secrets are made up."""

import base64
import json
from unittest.mock import patch
from urllib.parse import urlsplit

import pytest
from nacl.exceptions import CryptoError
from nacl.public import Box, PrivateKey, PublicKey

from custom_components.easykey import api

LOCK_ID = "TESTLOCK0001"
EMAIL = "someone@example.invalid"
PASSWORD = "made-up-password"


class FakeResponse:
    def __init__(self, status, body):
        self.status = status
        self._body = body

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return False

    async def read(self):
        return (
            self._body
            if isinstance(self._body, bytes)
            else json.dumps(self._body).encode()
        )


class FakeCloud:
    def __init__(self):
        self.server_key = PrivateKey.generate()
        self.client_key = PrivateKey.generate()
        self.password = PASSWORD
        self.exists = 1
        self.token_number = 0
        self.expires = 7200
        self.device_type = 9
        self.status = {"deviceId": LOCK_ID, "onlineStatus": 2, "lockStatus": 0}
        self.ability = None
        self.logs = [
            {"lockevent": 3, "time": 1766620000, "type": 255},
            {"lockevent": 4, "time": 1766620800, "type": 4, "name": "Tester"},
        ]
        self.gateway = "https://hub-gw-test.cone-x.com/api"
        self.name = "Front door"
        self.extend = {
            "battery": 80,
            "fwversion": "V1.0",
            "hardversion": "V0.1",
            "wfwversion": "V2.0",
            "whardversion": "V0.2",
            "wmode": "WIFI-PART",
            "wsn": "TESTWIFI0001",
            "voice": 0,
            "language": "en",
            "timezone": "Asia/Singapore",
            "leavemode": 0,
            "autolock": 1,
            "insidelock": 1,
            "safemode": 0,
            "pushenable": 0,
            "hijack": 0,
            "password1": "secret-one",
            "password2": "secret-two",
            "keys": [
                {"type": 4, "index": 2, "name": "Left thumb", "scheduletype": 1},
                {"type": 4, "index": 1, "name": "", "scheduletype": 1},
                {
                    "type": 3,
                    "index": 0,
                    "name": "Cleaner",
                    "scheduletype": 3,
                    "start": "1766620800",
                    "end": "1766707200",
                },
                {"type": 99, "index": 0},
            ],
        }
        self.alerts = []
        self.shared = 1
        self.accounts = {}
        self.invitations = []
        self.records = []
        self.received = []
        self.left = False
        self.newest = {}
        self.confirmed = []
        self.messages = {"lock": [], "account": []}
        self.push = 1
        self.fail = {}
        self.calls = []

    @property
    def sign_token(self):
        return f"sign-{self.token_number}"

    def tokens(self):
        self.token_number += 1
        return {
            "accessToken": f"access-{self.token_number}",
            "signToken": self.sign_token,
            "refreshToken": "refresh",
            "accessExpiresIn": self.expires,
            "pushEnable": self.push,
        }

    def post(self, url, *, data, headers, **kwargs):
        parts = urlsplit(url)
        path = parts.path.removeprefix("/api")
        request = json.loads(data)
        self.calls.append((parts.hostname, path, request["data"]))
        assert parts.scheme == "https" and parts.hostname.endswith(".cone-x.com")
        assert kwargs["allow_redirects"] is False
        if path in self.fail:
            failure = self.fail[path]
            if isinstance(failure, Exception):
                raise failure
            return FakeResponse(*failure)
        unsigned = {
            "/v1/account-node-query",
            "/v3/outer-challenge",
            "/v1/signin",
            "/v1/refresh-token",
            "/v3/signout",
            "/v1/app-startup",
        }
        if path in unsigned:
            assert "Authorization" not in headers
        else:
            timestamp = int(headers["X-UAC-Signature"].split(";")[1])
            if headers["Authorization"] != f"Bearer access-{self.token_number}":
                return FakeResponse(
                    200, {"status": "error", "code": 1101, "message": ""}
                )
            assert headers["X-UAC-Signature"] == api.sign(
                parts.path, data, self.sign_token, timestamp
            )
        return self.answer(path, request["data"])

    def answer(self, path, data):
        result = None
        if path == "/v1/account-node-query":
            known = data["username"] == EMAIL or data["username"] in self.accounts
            result = {
                "accountExisted": self.exists if known else 0,
                "uacNodeUrl": "https://uac-node-test.cone-x.com/api",
                "sdcUrl": "https://sdc-test.cone-x.com/api",
            }
        elif path == "/v3/outer-challenge":
            result = {
                "clientSecretKey": base64.b64encode(bytes(self.client_key)).decode(),
                "serverPubKey": base64.b64encode(
                    bytes(self.server_key.public_key)
                ).decode(),
            }
        elif path == "/v1/signin":
            box = Box(self.server_key, PublicKey(bytes(self.client_key.public_key)))
            try:
                sent = box.decrypt(
                    base64.b64decode(data["password"]), base64.b64decode(data["nonce"])
                ).decode()
            except CryptoError:
                sent = None
            if sent != self.password:
                return FakeResponse(
                    200, {"status": "error", "code": 1002, "message": "no"}
                )
            result = self.tokens()
        elif path == "/v1/refresh-token":
            result = self.tokens()
        elif path == "/v3/signout":
            assert data["refreshToken"] == "refresh"
            self.token_number += 1
            result = {}
        elif path == "/v3/device-list":
            context = json.dumps(
                {"config": {"appSdcUrl": "https://sdc-dev.cone-x.com/api"}}
            )
            result = {
                "conDevices": []
                if self.left
                else [
                    {
                        "deviceId": LOCK_ID,
                        "deviceType": self.device_type,
                        "aliasName": self.name,
                        "conType": self.shared,
                    }
                ],
                "devGenerals": [
                    {"deviceId": LOCK_ID, "context": context.replace('"', '\\"')}
                ],
            }
        elif path == "/v1/app-startup":
            result = {
                "appConfig": {
                    "gatewayUrl": "https://hub-gw-region.cone-x.com/api",
                    "lockUrl": "https://lock-gw-region.cone-x.com/api",
                    "emcPortalUrl": "https://emc-portal-test.cone-x.com/api",
                }
            }
        elif path == "/v1/dev-config":
            result = {
                "devices": [
                    {
                        "deviceId": LOCK_ID,
                        "gatewayUrl": self.gateway,
                        "emcUrl": "https://emc-test.cone-x.com/api",
                        "subDevConfigs": {
                            "2.appGatewayUrl": "https://lock-gw-test.cone-x.com/api"
                        },
                    }
                ]
            }
        elif path == "/v2/devstatus":
            result = {"value": [self.status]}
        elif path == "/v3/dev/detail":
            assert data["devs"][0]["isshare"] == self.shared
            result = [
                {
                    "deviceid": LOCK_ID,
                    "_id": "record",
                    "mode": "TEST-MODEL",
                    "umode": "UPDATE-MODEL",
                    "ability": self.ability,
                    "networkConfig": {
                        "ssid": "TestWifi",
                        "wifiSignal": -49,
                    },
                    "extend": self.extend,
                }
            ]
        elif path in {"/v1/query-fw", "/v2/upgrade-confirm"}:
            models = {LOCK_ID: "UPDATE-MODEL", "TESTWIFI0001": "WIFI-PART"}
            for part in data["devices"]:
                assert (part["type"], part["mode"]) == (9, models[part["deviceId"]])
            if path == "/v2/upgrade-confirm":
                assert (data["deviceId"], data["type"]) == (LOCK_ID, 9)
                self.confirmed.append(
                    {p["deviceId"]: p["version"] for p in data["devices"]}
                )
                result = {"success": True}
            else:
                result = {
                    "devices": [
                        {
                            "deviceId": p["deviceId"],
                            "version": self.newest.get(p["deviceId"], p["version"]),
                            "releaseNoteUrl": "https://example.com/notes",
                        }
                        for p in data["devices"]
                    ]
                }
        elif path == "/v3/change-alias-name":
            assert data["deviceId"] == LOCK_ID
            self.name = data["name"]
        elif path == "/v1/hijack/update":
            (alert,) = (a for a in self.alerts if a["_id"] == data["hid"])
            alert.update({k: v for k, v in data.items() if k != "hid"})
        elif path == "/v1/hijack/delete":
            self.alerts = [a for a in self.alerts if a["_id"] != data["hid"]]
        elif path in {
            "/v3/dev/postinfo",
            "/v2/dev/keyname",
            "/v1/dev/rpassword",
            "/v1/hijack/list",
            "/v1/hijack/create",
        }:
            assert (data.pop("did"), data.pop("deviceid")) == ("record", LOCK_ID)
            if path == "/v3/dev/postinfo":
                assert set(data) <= {"pushenable", "hijack"}
                self.extend.update(data)
            elif path == "/v2/dev/keyname":
                (new,) = data["devs"]
                for key in self.extend["keys"]:
                    if (key["type"], key["index"]) == (new["type"], new["index"]):
                        key["name"] = new["name"]
            elif path == "/v1/dev/rpassword":
                result = {"rpassword": "00123456"}
            elif path == "/v1/hijack/list":
                result = {"hijack": self.alerts}
            else:
                (key,) = data.pop("keys")
                self.alerts.append({"_id": f"alert-{key['index']}", **key, **data})
        elif path == "/v1/share-receiving-info":
            result = self.received
        elif path == "/v1/delete-sharing":
            assert data == {"deviceId": LOCK_ID, "senderUid": "owner-id"}
            self.left = True
        elif path == "/v1/share-sending-info":
            result = self.invitations
        elif path == "/v1/add-share-entry":
            assert (data["deviceId"], data["ext"]) == (LOCK_ID, {"deviceType": 9})
            assert data["receiverType"] == "email"
            result = {
                "receiverUid": self.accounts[data["receiverName"]],
                "receiverName": data["receiverName"],
                "member": data["member"],
                "deviceId": LOCK_ID,
                "sendStatus": 0,
            }
            self.invitations.append(result)
        elif path == "/v1/del-share-entry":
            assert data["deviceId"] == LOCK_ID
            self.invitations = [
                i for i in self.invitations if i["receiverUid"] != data["receiverUid"]
            ]
        elif path in {"/v2/dev/shareinfo", "/v2/dev/share", "/v2/share/delete"}:
            assert (data["did"], data["deviceid"]) == ("record", LOCK_ID)
            if path == "/v2/dev/share":
                self.records.append(data)
            elif path == "/v2/share/delete":
                self.records = [
                    r for r in self.records if r["userid"] != data["userid"]
                ]
            else:
                result = self.records
        elif path == "/v1/push-config":
            self.push = data["pushEnable"]
        elif path in {"/v1/9/alarms-list", "/v1/list-user-eventmsg"}:
            account = path == "/v1/list-user-eventmsg"
            assert data.get("deviceId") == (None if account else LOCK_ID)
            assert len(data["cdate"]) == 8
            found = [
                m
                for m in self.messages["account" if account else "lock"]
                if m["ctime"] < data.get("ctime", "9")
            ][: data["limit"]]
            result = {"alarms": found, "ctime": found[-1]["ctime"] if found else None}
        elif path == "/v1/dev/showlog":
            start = (data["page"] - 1) * data["limit"]
            result = {"logs": self.logs[start : start + data["limit"]]}
        else:
            raise AssertionError(f"unexpected path {path}")
        return FakeResponse(200, {"status": "ok", "code": 0, "result": result})


@pytest.fixture
def cloud():
    return FakeCloud()


@pytest.fixture
def client(cloud):
    return api.EasyKeyClient(cloud, EMAIL, "agent", "SG")


@pytest.fixture(autouse=True)
def _custom_integrations(enable_custom_integrations):
    return


@pytest.fixture
def patched_cloud(cloud):
    with (
        patch(
            "custom_components.easykey.async_get_clientsession",
            return_value=cloud,
        ),
        patch(
            "custom_components.easykey.config_flow.async_get_clientsession",
            return_value=cloud,
        ),
    ):
        yield cloud
