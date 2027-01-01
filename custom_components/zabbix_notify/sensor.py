"""Sensors: open Zabbix problems, time of the last event and the host list."""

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
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import ZabbixConfigEntry
from .api import ZabbixApiError
from .const import DOMAIN, MAX_ATTRIBUTE_PROBLEMS, SEVERITY_KEYS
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
    async_add_entities([OpenProblemsSensor(hub), LastReceivedSensor(hub)])
    async_add_entities([HostsSensor(hub)], update_before_add=True)


def _device_info(hub: ZabbixHub) -> DeviceInfo:
    return DeviceInfo(
        identifiers={(DOMAIN, hub.entry.entry_id)},
        name=hub.entry.title,
        manufacturer="Zabbix",
        model="Zabbix API",
    )


class _ZabbixSensor(CoordinatorEntity[ZabbixHub], SensorEntity):
    _attr_has_entity_name = True

    def __init__(self, hub: ZabbixHub, key: str) -> None:
        super().__init__(hub)
        self._hub = hub
        self._attr_translation_key = key
        self._attr_unique_id = f"{hub.entry.entry_id}_{key}"
        self._attr_device_info = _device_info(hub)


class OpenProblemsSensor(_ZabbixSensor):
    """Problems that are currently open in Zabbix (unavailable while Zabbix is)."""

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
    """When the last problem, change or recovery was announced."""

    _attr_device_class = SensorDeviceClass.TIMESTAMP
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, hub: ZabbixHub) -> None:
        super().__init__(hub, "last_received")

    @property
    def available(self) -> bool:
        return True

    @property
    def native_value(self) -> datetime | None:
        return self._hub.last_received


class HostsSensor(SensorEntity):
    """Every Zabbix host, read once a minute.

    The dashboard builds its Hosts and Smart home views from the `result` attribute.
    """

    _attr_has_entity_name = True
    _attr_name = "Hosts"
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = "hosts"
    _attr_icon = "mdi:server-network"
    # Large and only useful live; keep it out of the recorder database.
    _unrecorded_attributes = frozenset({"result"})

    def __init__(self, hub: ZabbixHub) -> None:
        self._api = hub.api
        self._attr_unique_id = f"{hub.entry.entry_id}_hosts"
        self._attr_device_info = _device_info(hub)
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
