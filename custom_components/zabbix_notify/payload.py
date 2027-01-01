"""One Zabbix event, as the notification texts and the delivery paths use it."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(slots=True)
class ZabbixEvent:
    """A new problem, a change of a problem or its recovery."""

    kind: str
    event_id: str = ""
    trigger_id: str = ""
    name: str = ""
    host: str = ""
    severity: int = 0
    opdata: str = ""
    update_action: str = ""
    update_message: str = ""
    update_user: str = ""
    duration: str = ""
    zabbix_url: str = ""
    tags: list[dict[str, str]] = field(default_factory=list)
