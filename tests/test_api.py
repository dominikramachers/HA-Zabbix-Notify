"""Item selection and helpers of the read-only Zabbix API client."""

from __future__ import annotations

from custom_components.zabbix_notify.api import (
    api_endpoint,
    downsample,
    select_items,
)


def _item(itemid: str, name: str, key: str = "x", value_type: str = "0", **extra) -> dict:
    return {
        "itemid": itemid,
        "name": name,
        "key_": key,
        "units": "%",
        "value_type": value_type,
        "lastvalue": "1",
        "lastclock": "1700000000",
        "state": "0",
        **extra,
    }


def test_endpoint_is_built_from_frontend_address():
    assert api_endpoint("https://zbx.example/") == "https://zbx.example/api_jsonrpc.php"
    assert api_endpoint("https://zbx.example/api_jsonrpc.php") == "https://zbx.example/api_jsonrpc.php"


def test_known_items_get_labels_and_charts():
    metrics, charts = select_items(
        [
            _item("1", "CPU utilization", "system.cpu.util"),
            _item("2", "Memory utilization", "vm.memory.utilization"),
            _item("3", "Version", "agent.version", value_type="1"),
        ]
    )
    labels = {m["label"] for m in metrics}
    assert {"cpu", "memory", "version"} <= labels
    assert {c["itemid"] for c in charts} == {"1", "2"}


def test_cpu_idle_is_not_the_cpu_value():
    metrics, _ = select_items(
        [
            _item("1", "CPU idle time", "system.cpu.util[,idle]"),
            _item("2", "CPU user time", "system.cpu.util[,user]"),
            _item("3", "CPU utilization", "system.cpu.util"),
        ]
    )
    cpu = [m for m in metrics if m["label"] == "cpu"]
    assert [m["itemid"] for m in cpu] == ["3"]


def test_unusable_items_are_skipped():
    metrics, _ = select_items(
        [
            _item("1", "CPU utilization", "system.cpu.util", lastclock="0"),
            _item("2", "Memory utilization", "vm.memory.utilization", state="1"),
        ]
    )
    assert metrics == []


def test_unknown_host_falls_back_to_numeric_items():
    metrics, charts = select_items(
        [_item("1", "Foo"), _item("2", "Bar"), _item("3", "Text", value_type="4")]
    )
    assert {m["itemid"] for m in metrics} == {"1", "2"}
    assert all(m["label"] is None for m in metrics)
    assert len(charts) == 2


def test_downsample_limits_points():
    points = [(float(i), float(i)) for i in range(1000)]
    result = downsample(points, 100)
    assert len(result) == 100
    assert result[0][1] < result[-1][1]
    assert downsample(points[:10], 100) == [[t, v] for t, v in points[:10]]


def test_downsample_sorts_newest_first_input():
    points = [(float(i), float(i)) for i in range(10, 0, -1)]
    result = downsample(points, 100)
    assert [t for t, _ in result] == sorted(t for t, _ in result)
