"""Websocket commands used by the dashboard panel."""

from __future__ import annotations

import voluptuous as vol

from homeassistant.components import websocket_api
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import config_validation as cv

from .api import RANGES, ZabbixApi, ZabbixApiError
from .const import DOMAIN, KEY_APIS


def _api_for(hass: HomeAssistant, entry_id: str | None) -> ZabbixApi | None:
    apis: dict[str, ZabbixApi] = hass.data.get(DOMAIN, {}).get(KEY_APIS, {})
    if entry_id:
        return apis.get(entry_id)
    return next(iter(apis.values()), None)


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/host_detail",
        vol.Required("hostid"): vol.All(cv.string, vol.Match(r"^\d{1,20}$")),
        vol.Optional("range", default="1h"): vol.In(list(RANGES)),
        vol.Optional("entry_id"): cv.string,
    }
)
@websocket_api.require_admin
@websocket_api.async_response
async def ws_host_detail(hass: HomeAssistant, connection, msg: dict) -> None:
    """Values and chart data of one Zabbix host."""
    api = _api_for(hass, msg.get("entry_id"))
    if api is None:
        connection.send_error(msg["id"], "not_configured", "No Zabbix API token is set")
        return
    try:
        result = await api.host_detail(msg["hostid"], msg["range"])
    except ZabbixApiError as err:
        connection.send_error(msg["id"], "zabbix_error", str(err))
        return
    connection.send_result(msg["id"], result)


@callback
def async_register_commands(hass: HomeAssistant) -> None:
    websocket_api.async_register_command(hass, ws_host_detail)
