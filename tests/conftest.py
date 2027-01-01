"""Shared fixtures and a small stand-in for the Zabbix API."""

from unittest.mock import patch

import pytest

from custom_components.zabbix_notify.api import ZabbixApi, ZabbixApiError

pytest_plugins = "pytest_homeassistant_custom_component"

START = 1_800_000_000


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    """Allow Home Assistant to load the custom integration under test."""
    yield


class FakeZabbix:
    """Answers the API methods the integration uses from a few dictionaries."""

    def __init__(self) -> None:
        self.rows: dict[str, dict] = {}
        self.events: dict[str, dict] = {}
        # trigger id -> (host name, host group id); unmonitored triggers are not in here
        self.triggers: dict[str, tuple[str, str]] = {
            "77": ("srv01", "2"),
            "78": ("srv02", "3"),
        }
        self.groups = {"1": "DORALAB", "2": "DORALAB/Home", "3": "Other"}
        self.error: str | None = None
        self._ack_id = 0

    def problem(self, event_id="1001", trigger="77", severity=4, **extra) -> dict:
        row = {
            "eventid": event_id,
            "objectid": trigger,
            "name": "High CPU",
            "severity": str(severity),
            "clock": str(START),
            "r_eventid": "0",
            "r_clock": "0",
            "acknowledged": "0",
            "suppressed": "0",
            "cause_eventid": "0",
            "opdata": "load: 9.1",
            "acknowledges": [],
            "tags": [{"tag": "site", "value": "home"}],
            **extra,
        }
        self.rows[event_id] = row
        self.events[event_id] = row
        return row

    def update(self, event_id, action, message="", old=0, new=0) -> None:
        self._ack_id += 1
        row = self.rows[event_id]
        if action & 2:
            row["acknowledged"] = "1"
        if action & 8:
            row["severity"] = str(new)
        row["acknowledges"] = [
            *row["acknowledges"],
            {
                "acknowledgeid": str(self._ack_id),
                "userid": "7",
                "action": str(action),
                "message": message,
                "old_severity": str(old),
                "new_severity": str(new),
            },
        ]

    def resolve(self, event_id, after=300, listed=True) -> None:
        """Resolve a problem; ``listed=False``: long ago, problem.get no longer has it."""
        row = self.rows[event_id]
        recovery = f"9{event_id}"
        row["r_eventid"] = recovery
        row["r_clock"] = str(START + after)
        self.events[recovery] = {"eventid": recovery, "clock": str(START + after)}
        if not listed:
            del self.rows[event_id]

    async def call(self, method: str, params: dict):
        if self.error:
            raise ZabbixApiError(self.error)
        if method == "problem.get":
            if params.get("countOutput"):
                return str(len(self.rows))
            return [dict(row) for row in self.rows.values()]
        if method == "trigger.get":
            return [
                {"triggerid": t, "hosts": [{"host": host, "name": host}]}
                for t, (host, group) in self.triggers.items()
                if t in params["triggerids"]
                and ("groupids" not in params or group in params["groupids"])
            ]
        if method == "event.get":
            return [dict(self.events[e]) for e in params["eventids"] if e in self.events]
        if method == "hostgroup.get":
            return [{"groupid": g, "name": n} for g, n in self.groups.items()]
        if method == "user.get":
            return [{"username": "dr", "name": "Dominik", "surname": ""}]
        if method == "host.get":
            return []
        raise AssertionError(f"unexpected API method {method}")


@pytest.fixture
def zabbix():
    fake = FakeZabbix()
    with patch.object(ZabbixApi, "call", new=fake.call):
        yield fake
