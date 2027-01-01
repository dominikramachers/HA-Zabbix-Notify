"""Config, reconfigure and options flow tests."""

from __future__ import annotations

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from homeassistant import config_entries
from homeassistant.data_entry_flow import FlowResultType

from custom_components.zabbix_notify.const import DOMAIN

DATA = {"url": "https://zabbix.example", "api_token": "tok", "tag_prefix": "tagprefx"}
INPUT = {"name": "Main Zabbix", "url": "https://zabbix.example/", "api_token": " tok "}


async def _unload_all(hass):
    await hass.async_block_till_done()
    for entry in hass.config_entries.async_entries(DOMAIN):
        await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()


async def _start(hass):
    return await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )


async def test_user_flow_connects_and_rejects_duplicates(hass, zabbix):
    result = await _start(hass)
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.flow.async_configure(result["flow_id"], dict(INPUT))
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Main Zabbix"
    assert result["data"]["url"] == "https://zabbix.example"
    assert result["data"]["api_token"] == "tok"
    assert result["data"]["tag_prefix"]

    result = await _start(hass)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], dict(INPUT))
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"
    await _unload_all(hass)


@pytest.mark.parametrize(
    ("api_error", "url", "expected"),
    [
        ("Not authorized.", "https://zabbix.example", "invalid_auth"),
        ("Zabbix API not reachable: x", "https://zabbix.example", "cannot_connect"),
        (None, "zabbix.local", "invalid_url"),
    ],
)
async def test_user_flow_errors(hass, zabbix, api_error, url, expected):
    zabbix.error = api_error
    result = await _start(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {**INPUT, "url": url}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": expected}


async def _entry(hass):
    entry = MockConfigEntry(domain=DOMAIN, title="Zabbix", version=2, data=DATA)
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def test_reconfigure_keeps_token_when_left_empty(hass, zabbix):
    entry = await _entry(hass)
    result = await entry.start_reconfigure_flow(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"url": "https://new.example"}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reconfigure_successful"
    assert entry.data["url"] == "https://new.example"
    assert entry.data["api_token"] == "tok"
    assert entry.data["tag_prefix"] == "tagprefx"
    await _unload_all(hass)


def _options_input(**extra) -> dict:
    return {
        "scan_interval": 45,
        "min_severity": "2",
        "host_groups": ["1"],
        "language": "de",
        "use_notification_center": True,
        "persistent_notification": True,
        "link_to_zabbix": True,
        "icon": "",
        "notify_problem": [],
        "notify_update": [],
        "notify_resolved": [],
        **extra,
    }


async def test_options_are_saved_and_normalized(hass, zabbix):
    entry = await _entry(hass)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        _options_input(icon="  /local/zabbix.png ", zabbix_url=" https://front.example/ "),
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert entry.options["scan_interval"] == 45
    assert entry.options["host_groups"] == ["1"]
    assert entry.options["icon"] == "/local/zabbix.png"
    assert entry.options["zabbix_url"] == "https://front.example"
    await _unload_all(hass)


async def test_options_invalid_values_show_errors(hass, zabbix):
    entry = await _entry(hass)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], _options_input(icon="javascript:alert(1)", zabbix_url="zabbix.local")
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"icon": "invalid_icon", "zabbix_url": "invalid_url"}
    assert "icon" not in entry.options
    await _unload_all(hass)
