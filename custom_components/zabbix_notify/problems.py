"""Reads problems from the Zabbix API and describes what changed about them."""

from __future__ import annotations

import re
from typing import Any

from .api import ZabbixApi, ZabbixApiError
from .texts import SEVERITY_NAMES

_AUTH_ERROR = re.compile(
    r"not authori[sz]ed|re-?login|session terminated|token expired|\b401\b", re.IGNORECASE
)
_UNKNOWN = "*UNKNOWN*"

# Bits of the "action" field of a problem update. The words are the ones Zabbix itself uses in
# {EVENT.UPDATE.ACTION}, so texts.py can translate them.
_ACTION_BITS = (
    (1, "closed"),
    (2, "acknowledged"),
    (16, "unacknowledged"),
    (4, "commented"),
    (32, "suppressed"),
    (64, "unsuppressed"),
    (128, "converted to cause"),
    (256, "converted to symptom"),
)
_SEVERITY_BIT = 8


def is_auth_error(err: ZabbixApiError) -> bool:
    """Did Zabbix refuse the token (as opposed to being unreachable)?"""
    return bool(_AUTH_ERROR.search(str(err)))


def number(value: Any) -> int:
    """The API sends numbers as strings."""
    try:
        return int(value)
    except (TypeError, ValueError):
        return 0


def text(value: Any, limit: int = 1000) -> str:
    result = str(value or "").strip()
    return "" if result == _UNKNOWN else result[:limit]


def is_resolved(row: dict[str, Any]) -> bool:
    return number(row.get("r_eventid")) != 0


def latest_update_id(row: dict[str, Any]) -> int:
    return max(
        (number(ack.get("acknowledgeid")) for ack in row.get("acknowledges") or []),
        default=0,
    )


def format_duration(seconds: int) -> str:
    if seconds < 60:
        return f"{max(0, seconds)}s"
    hours, minutes = divmod(seconds // 60, 60)
    days, hours = divmod(hours, 24)
    return " ".join(
        f"{value}{unit}" for value, unit in ((days, "d"), (hours, "h"), (minutes, "m")) if value
    )


def _severity_word(value: Any) -> str:
    names = SEVERITY_NAMES["en"]
    return names[max(0, min(len(names) - 1, number(value)))]


def describe_updates(updates: list[dict[str, Any]]) -> tuple[str, str]:
    """Return (actions, comment) for the updates added since the last read."""
    updates = sorted(updates, key=lambda ack: number(ack.get("acknowledgeid")))
    actions: list[str] = []
    comments: list[str] = []
    severities: list[tuple[Any, Any]] = []
    for ack in updates:
        bits = number(ack.get("action"))
        for bit, word in _ACTION_BITS:
            if bits & bit and word not in actions:
                actions.append(word)
        if bits & _SEVERITY_BIT:
            severities.append((ack.get("old_severity"), ack.get("new_severity")))
        if comment := text(ack.get("message"), 2000):
            comments.append(comment)
    if severities:
        actions.append(
            f"changed severity from {_severity_word(severities[0][0])} "
            f"to {_severity_word(severities[-1][1])}"
        )
    return ", ".join(actions), " / ".join(comments)


async def fetch_problems(api: ZabbixApi) -> list[dict[str, Any]]:
    """Open and recently resolved trigger problems, oldest first."""
    return (
        await api.call(
            "problem.get",
            {
                "source": 0,
                "object": 0,
                "recent": True,
                "output": "extend",
                "selectAcknowledges": "extend",
                "selectTags": ["tag", "value"],
                "sortfield": ["eventid"],
                "sortorder": "ASC",
            },
        )
        or []
    )


async def fetch_group_ids(api: ZabbixApi, selected: list[str]) -> list[str]:
    """The selected host groups including their subgroups (\"Parent/Child\")."""
    rows = await api.call("hostgroup.get", {"output": ["groupid", "name"]}) or []
    parents = tuple(f"{row['name']}/" for row in rows if str(row["groupid"]) in selected)
    return [
        str(row["groupid"])
        for row in rows
        if str(row["groupid"]) in selected or (parents and row["name"].startswith(parents))
    ]


async def fetch_trigger_hosts(
    api: ZabbixApi, trigger_ids: list[str], group_ids: list[str] | None
) -> dict[str, str]:
    """Host name per trigger that Zabbix actually monitors right now.

    Disabled triggers, items and hosts and triggers that depend on another active trigger are
    left out, like in the Zabbix frontend. ``group_ids`` None means no host group filter.
    """
    if not trigger_ids or group_ids == []:
        return {}
    params: dict[str, Any] = {
        "triggerids": trigger_ids,
        "output": ["triggerid"],
        "selectHosts": ["host", "name"],
        "monitored": True,
        "skipDependent": True,
    }
    if group_ids:
        params["groupids"] = group_ids
    rows = await api.call("trigger.get", params) or []
    result: dict[str, str] = {}
    for row in rows:
        hosts = row.get("hosts") or [{}]
        result[str(row["triggerid"])] = hosts[0].get("name") or hosts[0].get("host") or ""
    return result


async def fetch_recoveries(api: ZabbixApi, event_ids: list[str]) -> dict[str, int]:
    """Recovery time of those events that were resolved (for ones no longer listed)."""
    events = (
        await api.call(
            "event.get",
            {
                "eventids": event_ids,
                "source": 0,
                "object": 0,
                "output": ["eventid", "clock", "r_eventid"],
            },
        )
        or []
    )
    recovery_ids = {
        str(e["eventid"]): str(e["r_eventid"]) for e in events if number(e.get("r_eventid"))
    }
    if not recovery_ids:
        return {}
    rows = (
        await api.call(
            "event.get",
            {"eventids": list(recovery_ids.values()), "output": ["eventid", "clock"]},
        )
        or []
    )
    clocks = {str(row["eventid"]): number(row.get("clock")) for row in rows}
    return {event_id: clocks.get(r_id, 0) for event_id, r_id in recovery_ids.items()}
