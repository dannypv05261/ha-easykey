"""Finding locks: on the network, and later in the account."""

import json
from dataclasses import replace
from datetime import timedelta
from pathlib import Path
from types import SimpleNamespace

import pytest
from homeassistant.config_entries import SOURCE_DHCP, SOURCE_IGNORE, ConfigEntryState
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.service_info.dhcp import DhcpServiceInfo

from custom_components.easykey import coordinator, network
from custom_components.easykey.api import EasyKeyError
from custom_components.easykey.const import DOMAIN, LOCK_MAC_PREFIX

from .test_integration import USER_INPUT, poll, setup

LOCK = DhcpServiceInfo(ip="192.0.2.10", hostname="", macaddress="64ff0a000001")
OTHER = DhcpServiceInfo(ip="192.0.2.11", hostname="tv", macaddress="020000000001")


async def discover(hass, info=LOCK):
    return await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_DHCP}, data=info
    )


def test_manifest_looks_for_the_same_prefix():
    manifest = Path(network.__file__).with_name("manifest.json")
    assert json.loads(manifest.read_text())["dhcp"] == [
        {"macaddress": f"{LOCK_MAC_PREFIX.upper()}*"}
    ]


async def test_discovered_lock_leads_to_the_sign_in(hass, patched_cloud):
    result = await discover(hass)
    assert (result["type"], result["step_id"]) == ("form", "user")
    (flow,) = hass.config_entries.flow.async_progress()
    assert flow["context"]["title_placeholders"] == {"name": "Door lock (192.0.2.10)"}
    # A second lock does not add a second card.
    second = DhcpServiceInfo(ip="192.0.2.12", hostname="", macaddress="64ff0a000002")
    assert (await discover(hass, second))["type"] == "abort"

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], USER_INPUT
    )
    await hass.async_block_till_done()
    assert result["type"] == "create_entry"
    assert (await discover(hass))["type"] == "abort"


async def test_setup_by_hand_takes_the_card_away(hass, patched_cloud):
    await discover(hass)
    await setup(hass)
    assert hass.config_entries.flow.async_progress() == []


async def test_ignored_lock_stays_away(hass, patched_cloud):
    result = await discover(hass)
    (flow,) = hass.config_entries.flow.async_progress()
    await hass.config_entries.flow.async_init(
        DOMAIN,
        context={"source": SOURCE_IGNORE},
        data={"unique_id": flow["context"]["unique_id"], "title": "Door lock"},
    )
    await hass.async_block_till_done()
    assert result["flow_id"] not in {
        flow["flow_id"] for flow in hass.config_entries.flow.async_progress()
    }
    assert (await discover(hass))["type"] == "abort"


def address(hass):
    registry = er.async_get(hass)
    return tuple(
        (
            entity_id := registry.async_get_entity_id(
                "sensor", DOMAIN, f"TESTLOCK0001_{key}"
            )
        )
        and hass.states.get(entity_id).state
        for key in ("ip_address", "mac_address")
    )


@pytest.mark.parametrize(
    ("found", "expected"),
    [
        ([LOCK, OTHER], ("192.0.2.10", "64:ff:0a:00:00:01")),
        ([OTHER], ("unknown", "unknown")),
        # Two candidates: do not guess.
        ([LOCK, LOCK], ("unknown", "unknown")),
    ],
)
async def test_address(hass, patched_cloud, monkeypatch, found, expected):
    seen = []
    hass.config.components.add("dhcp")
    monkeypatch.setattr(network, "async_discovered_service_info", lambda hass: seen)
    await setup(hass)
    assert address(hass) == ("unknown", "unknown")
    seen += found
    await poll(hass)
    assert address(hass) == expected


async def test_no_address_without_network_discovery(hass, patched_cloud):
    await setup(hass)
    assert address(hass) == (None, None)


def locks(hass, entry):
    return {
        next(iter(device.identifiers))[1]
        for device in dr.async_entries_for_config_entry(
            dr.async_get(hass), entry.entry_id
        )
        if next(iter(device.identifiers))[1].startswith("TESTLOCK")
        and not next(iter(device.identifiers))[1].endswith("_alerts")
    }


async def test_new_lock_appears_by_itself(hass, patched_cloud, monkeypatch):
    entry = await setup(hass)
    clock = [coordinator.time.monotonic()]
    monkeypatch.setattr(
        coordinator,
        "time",
        SimpleNamespace(time=coordinator.time.time, monotonic=lambda: clock[0]),
    )
    client = type(entry.runtime_data.client)
    get_locks, get_status = client.get_locks, client.get_status
    others, ready = [], False

    async def listed(self):
        (lock,) = await get_locks(self)
        return [replace(lock, device_id=device_id) for device_id in others]

    async def status(self, lock):
        if lock.device_id != "TESTLOCK0001" and not ready:
            raise EasyKeyError("not yet")
        return await get_status(self, replace(lock, device_id="TESTLOCK0001"))

    monkeypatch.setattr(client, "get_locks", listed)
    monkeypatch.setattr(client, "get_status", status)

    async def an_hour_later():
        clock[0] += timedelta(hours=1).total_seconds()
        await poll(hass)
        return locks(hass, entry)

    assert await an_hour_later() == {"TESTLOCK0001"}  # an empty answer
    assert entry.runtime_data.data

    others = ["TESTLOCK0001", "TESTLOCK0002"]
    assert await an_hour_later() == {"TESTLOCK0001"}
    assert entry.state is ConfigEntryState.LOADED

    ready = True
    await poll(hass)
    assert locks(hass, entry) == {"TESTLOCK0001"}  # not asked every minute
    assert await an_hour_later() == {"TESTLOCK0001", "TESTLOCK0002"}
    assert set(entry.runtime_data.data) == {"TESTLOCK0001", "TESTLOCK0002"}
