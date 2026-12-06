"""Sensors: open Zabbix problems, time of the last event and (with an API token) the host list."""

from __future__ import annotations

from collections import Counter
from datetime import datetime, timedelta
import logging
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import ZabbixConfigEntry
from .api import ZabbixApi, ZabbixApiError
from .const import DOMAIN, KEY_APIS, MAX_ATTRIBUTE_PROBLEMS, SEVERITY_KEYS
from .hub import ZabbixHub

_LOGGER = logging.getLogger(__name__)

SCAN_INTERVAL = timedelta(seconds=60)
HOST_FIELDS = ("hostid", "host", "name", "status", "maintenance_status")


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ZabbixConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    hub = entry.runtime_data
    entities: list[SensorEntity] = [OpenProblemsSensor(hub), LastReceivedSensor(hub)]
    api = hass.data.get(DOMAIN, {}).get(KEY_APIS, {}).get(entry.entry_id)
    if api is not None:
        entities.append(HostsSensor(hub, api))
    async_add_entities(entities, update_before_add=True)


class _ZabbixSensor(SensorEntity):
    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(self, hub: ZabbixHub, key: str) -> None:
        self._hub = hub
        self._attr_translation_key = key
        self._attr_unique_id = f"{hub.entry.entry_id}_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, hub.entry.entry_id)},
            name=hub.entry.title,
            manufacturer="Zabbix",
            model="Webhook media type",
        )

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(
            async_dispatcher_connect(self.hass, self._hub.signal, self._handle_update)
        )

    @callback
    def _handle_update(self) -> None:
        self.async_write_ha_state()


class OpenProblemsSensor(_ZabbixSensor):
    """Problems that are currently open according to the received events."""

    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = "problems"
    _attr_icon = "mdi:alert-circle-outline"
    # The list is large and only useful live; keep it out of the recorder database.
    _unrecorded_attributes = frozenset(
        {"problems", "zabbix_url", "problems_url", "affected_hosts"}
    )

    def __init__(self, hub: ZabbixHub) -> None:
        super().__init__(hub, "open_problems")

    @property
    def native_value(self) -> int:
        return self._hub.open_count

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        problems = sorted(
            self._hub.open.values(),
            key=lambda p: (p.get("severity", 0), p.get("since", "")),
            reverse=True,
        )
        counts = Counter(p.get("severity", 0) for p in problems)
        hosts = sorted({p.get("host", "") for p in problems if p.get("host")})
        return {
            "entry_id": self._hub.entry.entry_id,
            "by_severity": {key: counts.get(i, 0) for i, key in enumerate(SEVERITY_KEYS)},
            "affected_hosts": hosts,
            "zabbix_url": self._hub.base_url or None,
            "problems_url": self._hub.problems_url,
            "problems": [
                {
                    "event_id": p["event_id"],
                    "trigger_id": p.get("trigger_id", ""),
                    "host": p.get("host", ""),
                    "name": p.get("name", "")[:300],
                    "severity": SEVERITY_KEYS[p.get("severity", 0)],
                    "opdata": p.get("opdata", "")[:200],
                    "acknowledged": bool(p.get("acknowledged", False)),
                    "since": p.get("since"),
                    "url": self._hub.problem_url(p),
                }
                for p in problems[:MAX_ATTRIBUTE_PROBLEMS]
            ],
        }


class LastReceivedSensor(_ZabbixSensor):
    """When Home Assistant last heard from Zabbix (also set by the Test button)."""

    _attr_device_class = SensorDeviceClass.TIMESTAMP
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, hub: ZabbixHub) -> None:
        super().__init__(hub, "last_received")


    @property
    def native_value(self) -> datetime | None:
        return self._hub.last_received


class HostsSensor(_ZabbixSensor):
    """Every Zabbix host, read through the API token once a minute.

    The dashboard builds its Hosts and Smart home views from the `result` attribute.
    """

    _attr_should_poll = True
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = "hosts"
    _attr_icon = "mdi:server-network"
    # Large and only useful live; keep it out of the recorder database.
    _unrecorded_attributes = frozenset({"result"})

    def __init__(self, hub: ZabbixHub, api: ZabbixApi) -> None:
        super().__init__(hub, "hosts")
        self._attr_translation_key = None
        self._attr_name = "Hosts"
        self._api = api
        self._hosts: list[dict[str, str]] = []

    async def async_update(self) -> None:
        try:
            rows = await self._api.call(
                "host.get", {"output": list(HOST_FIELDS), "sortfield": "name"}
            )
        except ZabbixApiError as err:
            if self._attr_available:
                _LOGGER.warning("Could not read the Zabbix host list: %s", err)
            self._attr_available = False
            return
        self._attr_available = True
        self._hosts = [
            {key: str(row.get(key, "")) for key in HOST_FIELDS} for row in rows or []
        ]

    @property
    def native_value(self) -> int:
        return len(self._hosts)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {"result": self._hosts}
