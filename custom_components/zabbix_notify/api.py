"""Read-only client for the Zabbix API, used by the host popups of the dashboard.

The token never leaves Home Assistant: the panel asks the integration over the websocket and
the integration talks to Zabbix. Answers are cached for a few seconds, so several open
dashboards do not multiply the load on Zabbix.
"""

from __future__ import annotations

import asyncio
import json
import re
import time
from typing import Any

from aiohttp import ClientError, ClientTimeout

from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

RANGES: dict[str, int] = {"1h": 3600, "6h": 21600, "24h": 86400, "7d": 604800}
MAX_POINTS = 150
HISTORY_LIMIT = 5000
CACHE_TTL = 20
MAX_METRICS = 12
MAX_CHARTS = 4
MIN_CHARTS = 2

_NUMERIC = ("0", "3")  # float, unsigned

# CPU modes (idle, user, iowait ...) are parts of the load, not the utilization itself.
_CPU_TOTAL = r"^(?!.*\b(idle|user|iowait|steal|nice|softirq|interrupt|guest)\b)"

# What a host popup shows, in this order: (label, regex on "name key", chart, text allowed).
# The first matching item of each rule is used, so a new host with a known template needs no
# setup. Hosts without any match fall back to their first numeric items.
RULES: tuple[tuple[str, str, bool, bool], ...] = (
    ("cpu", _CPU_TOTAL + r".*cpu.*(utili[sz]ation|util\b|usage|auslastung)", True, False),
    ("memory", r"memory.*(utili[sz]ation|util\b|pused|usage)|(utili[sz]ation|pused).*memory|\bram\b", True, False),
    ("load", r"load average|cpu load|load.*avg|\bload\b", True, False),
    ("disk", r"pused|space.*util|disk.*util", True, False),
    ("queries", r"quer", True, False),
    ("blocked", r"block", False, False),
    ("streams", r"stream|sessions?\b", True, False),
    ("response", r"response time|latency|\brtt\b|ping", True, False),
    ("temperature", r"temperatur", True, False),
    ("humidity", r"humidity|feuchte", True, False),
    ("battery", r"batter|akku", True, False),
    ("signal", r"linkquality|rssi|signal", True, False),
    ("uptime", r"uptime", False, False),
    ("certificate", r"certificate|cert\b.*(valid|days|expir)", False, False),
    ("version", r"version", False, True),
)


def api_endpoint(url: str) -> str:
    """Address of the JSON-RPC endpoint for a frontend address or a full endpoint."""
    url = url.strip().rstrip("/")
    return url if url.endswith(".php") else f"{url}/api_jsonrpc.php"


class ZabbixApiError(Exception):
    """The Zabbix API could not be reached or refused the request."""


def _float(value: Any) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if number == number and abs(number) != float("inf") else None


def select_items(items: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Pick the items to show (metrics) and the ones to draw (charts) from a host's items."""
    usable = [
        item
        for item in items
        if item.get("state") != "1" and item.get("lastclock") not in (None, "", "0")
    ]
    usable.sort(key=lambda item: (len(item.get("name", "")), item.get("name", "")))
    taken: set[str] = set()
    metrics: list[dict[str, Any]] = []
    charts: list[dict[str, Any]] = []

    for label, pattern, chart, text_ok in RULES:
        regex = re.compile(pattern, re.IGNORECASE)
        for item in usable:
            if item["itemid"] in taken:
                continue
            numeric = item.get("value_type") in _NUMERIC
            if not numeric and not (text_ok and item.get("value_type") in ("1", "4")):
                continue
            if not regex.search(f"{item.get('name', '')} {item.get('key_', '')}"):
                continue
            taken.add(item["itemid"])
            metrics.append({**item, "label": label})
            if chart and numeric and len(charts) < MAX_CHARTS:
                charts.append(item)
            break

    for item in usable:
        if len(metrics) >= MAX_METRICS:
            break
        if item["itemid"] in taken or item.get("value_type") not in _NUMERIC:
            continue
        taken.add(item["itemid"])
        metrics.append({**item, "label": None})
        if len(charts) < MIN_CHARTS:
            charts.append(item)
    return metrics[:MAX_METRICS], charts


def downsample(points: list[tuple[float, float]], limit: int = MAX_POINTS) -> list[list[float]]:
    """Average neighbouring points down to at most ``limit`` points (sorted by time)."""
    points = sorted(points, key=lambda point: point[0])
    if len(points) <= limit:
        return [[t, v] for t, v in points]
    size = len(points) / limit
    result: list[list[float]] = []
    for index in range(limit):
        chunk = points[int(index * size) : int((index + 1) * size)]
        if chunk:
            result.append(
                [
                    round(sum(t for t, _ in chunk) / len(chunk)),
                    sum(v for _, v in chunk) / len(chunk),
                ]
            )
    return result


class ZabbixApi:
    """Minimal read-only JSON-RPC client."""

    def __init__(self, hass: HomeAssistant, url: str, token: str) -> None:
        self._hass = hass
        self._url = api_endpoint(url)
        self._token = token
        self._cache: dict[tuple, tuple[float, dict[str, Any]]] = {}

    async def call(self, method: str, params: dict[str, Any]) -> Any:
        session = async_get_clientsession(self._hass)
        body = json.dumps({"jsonrpc": "2.0", "method": method, "params": params, "id": 1})
        headers = {
            "Content-Type": "application/json-rpc",
            "Authorization": f"Bearer {self._token}",
        }
        try:
            async with session.post(
                self._url, data=body, headers=headers, timeout=ClientTimeout(total=20)
            ) as response:
                response.raise_for_status()
                data = await response.json(content_type=None)
        except (ClientError, TimeoutError, ValueError) as err:
            raise ZabbixApiError(f"Zabbix API not reachable: {err}") from err
        if not isinstance(data, dict):
            raise ZabbixApiError("Unexpected answer from the Zabbix API")
        if "error" in data:
            error = data["error"]
            raise ZabbixApiError(str(error.get("data") or error.get("message") or error))
        return data.get("result")

    async def _history(self, item: dict[str, Any], seconds: int, long: bool) -> list[list[float]]:
        start = int(time.time()) - seconds
        if long:
            rows = await self.call(
                "trend.get",
                {
                    "itemids": item["itemid"],
                    "time_from": start,
                    "output": ["clock", "value_avg"],
                    "limit": 1000,
                },
            )
            value_key = "value_avg"
        else:
            # Newest first: a very dense item hits the limit, and then the chart should end
            # at "now" and lose the start of the range, not the other way round.
            rows = await self.call(
                "history.get",
                {
                    "itemids": item["itemid"],
                    "history": int(item["value_type"]),
                    "time_from": start,
                    "sortfield": "clock",
                    "sortorder": "DESC",
                    "output": ["clock", "value"],
                    "limit": HISTORY_LIMIT,
                },
            )
            value_key = "value"
        points = []
        for row in rows or []:
            value = _float(row.get(value_key))
            if value is not None:
                points.append((float(row["clock"]), value))
        # trend.get has no sort option and history.get is read newest first: downsample sorts
        return downsample(points)

    async def host_detail(self, hostid: str, range_key: str) -> dict[str, Any]:
        """Host, problems, selected metrics and the chart data for one host."""
        if range_key not in RANGES:
            range_key = "1h"
        key = (hostid, range_key)
        cached = self._cache.get(key)
        if cached and time.monotonic() - cached[0] < CACHE_TTL:
            return cached[1]

        hosts, items, problems = await asyncio.gather(
            self.call(
                "host.get",
                {
                    "hostids": hostid,
                    "output": ["hostid", "host", "name", "status", "maintenance_status"],
                    "selectHostGroups": ["name"],
                    "selectTags": ["tag", "value"],
                },
            ),
            self.call(
                "item.get",
                {
                    "hostids": hostid,
                    "filter": {"status": 0},
                    "output": [
                        "itemid",
                        "name",
                        "key_",
                        "units",
                        "value_type",
                        "lastvalue",
                        "lastclock",
                        "state",
                    ],
                    "sortfield": "name",
                },
            ),
            self.call(
                "problem.get",
                {
                    "hostids": hostid,
                    "output": ["eventid", "name", "severity", "clock", "acknowledged"],
                    "sortfield": "eventid",
                    "sortorder": "DESC",
                    "limit": 20,
                },
            ),
        )
        if not hosts:
            raise ZabbixApiError("Host not found")
        host = hosts[0]
        metrics, chart_items = select_items(items or [])
        seconds = RANGES[range_key]
        histories = await asyncio.gather(
            *(self._history(item, seconds, range_key == "7d") for item in chart_items)
        )

        def shape(item: dict[str, Any]) -> dict[str, Any]:
            return {
                "itemid": item["itemid"],
                "name": item["name"],
                "key": item.get("key_", ""),
                "label": item.get("label"),
                "units": item.get("units", ""),
                "value": item.get("lastvalue", ""),
                "numeric": item.get("value_type") in _NUMERIC,
                "clock": int(item.get("lastclock") or 0),
            }

        result = {
            "host": {
                "hostid": host["hostid"],
                "host": host["host"],
                "name": host["name"],
                "disabled": host["status"] == "1",
                "maintenance": host["maintenance_status"] == "1",
                "groups": [g["name"] for g in host.get("hostgroups", [])],
                "tags": [{"tag": t["tag"], "value": t["value"]} for t in host.get("tags", [])],
            },
            "problems": [
                {
                    "eventid": p["eventid"],
                    "name": p["name"],
                    "severity": int(p["severity"]),
                    "since": int(p["clock"]),
                    "acknowledged": p["acknowledged"] == "1",
                }
                for p in problems or []
            ],
            "metrics": [shape(item) for item in metrics],
            "charts": [
                {**shape(item), "points": points}
                for item, points in zip(chart_items, histories, strict=True)
            ],
            "range": range_key,
            "fetched": int(time.time()),
        }
        self._cache[key] = (time.monotonic(), result)
        if len(self._cache) > 64:
            oldest = min(self._cache, key=lambda k: self._cache[k][0])
            self._cache.pop(oldest, None)
        return result
