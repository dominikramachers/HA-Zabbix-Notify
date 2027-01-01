"""Core logic: reads the problems from Zabbix, notices changes and delivers notifications."""

from __future__ import annotations

from datetime import datetime, timedelta
import json
import logging
from typing import Any

import voluptuous as vol

from homeassistant.components import persistent_notification
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_URL
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed, HomeAssistantError
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .api import ZabbixApi, ZabbixApiError
from .const import (
    CENTER_CATEGORY,
    CENTER_DOMAINS,
    CENTER_SERVICE,
    CENTER_TYPE_IDS,
    CONF_TAG,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
    EVENT_ZABBIX,
    KIND_PROBLEM,
    KIND_RESOLVED,
    KIND_UPDATE,
    MAX_DELIVERY_ATTEMPTS,
    MAX_SCAN_INTERVAL,
    MIN_SCAN_INTERVAL,
    OPT_HOST_GROUPS,
    OPT_ICON,
    OPT_LANGUAGE,
    OPT_LINK,
    OPT_MIN_SEVERITY,
    OPT_NOTIFY_PROBLEM,
    OPT_NOTIFY_RESOLVED,
    OPT_NOTIFY_UPDATE,
    OPT_PERSISTENT,
    OPT_SCAN_INTERVAL,
    OPT_USE_CENTER,
    OPT_ZABBIX_URL,
    SAVE_DELAY,
    SEVERITY_KEYS,
    STORAGE_VERSION,
    URGENT_SEVERITY,
)
from .payload import ZabbixEvent
from .problems import (
    describe_updates,
    fetch_group_ids,
    fetch_problems,
    fetch_recoveries,
    fetch_trigger_hosts,
    format_duration,
    is_auth_error,
    is_resolved,
    latest_update_id,
    number,
    text,
)
from .texts import (
    build_message,
    event_link,
    normalize_base_url,
    problems_link,
    resolve_language,
    type_name,
    zabbix_link,
)

_LOGGER = logging.getLogger(__name__)

_NOTIFY_OPTION = {
    KIND_PROBLEM: OPT_NOTIFY_PROBLEM,
    KIND_UPDATE: OPT_NOTIFY_UPDATE,
    KIND_RESOLVED: OPT_NOTIFY_RESOLVED,
}


class ZabbixHub(DataUpdateCoordinator[None]):
    """State and behaviour of one configured Zabbix source.

    ``problems`` holds every problem that is being followed. Besides the values shown in the
    dashboard an entry has ``ack_id`` (newest update already seen), ``hidden`` (currently
    filtered out, e.g. suppressed by a maintenance) and ``dismissed`` (hidden by the user).
    """

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, api: ZabbixApi) -> None:
        interval = number(entry.options.get(OPT_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL))
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=f"{DOMAIN} {entry.title}",
            update_interval=timedelta(
                seconds=max(MIN_SCAN_INTERVAL, min(MAX_SCAN_INTERVAL, interval))
            ),
        )
        self.entry = entry
        self.api = api
        self.problems: dict[str, dict[str, Any]] = {}
        self.last_received: datetime | None = None
        # Filter settings the stored problems were collected with, None before the first read
        self._filter: str | None = None
        self._attempts: dict[str, int] = {}
        self._users: dict[str, str] = {}
        self._saved = ""
        self._store: Store[dict[str, Any]] = Store(
            hass, STORAGE_VERSION, f"{DOMAIN}.{entry.entry_id}"
        )

    # ------------------------------------------------------------ properties

    @property
    def open(self) -> dict[str, dict[str, Any]]:
        """The problems to show: followed, not filtered out and not dismissed."""
        return {
            event_id: problem
            for event_id, problem in self.problems.items()
            if not problem.get("hidden") and not problem.get("dismissed")
        }

    @property
    def open_count(self) -> int:
        return len(self.open)

    @property
    def base_url(self) -> str:
        """Zabbix frontend address for links: the configured one, else derived from the API's."""
        if configured := normalize_base_url(self._opt(OPT_ZABBIX_URL, "")):
            return configured
        url = normalize_base_url(self.entry.data.get(CONF_URL))
        return url.rsplit("/", 1)[0] if url.endswith(".php") else url

    @property
    def problems_url(self) -> str | None:
        return problems_link(self.base_url)

    def problem_url(self, problem: dict[str, Any]) -> str | None:
        """Link to one open problem in the Zabbix frontend."""
        return event_link(
            self.base_url, problem.get("trigger_id", ""), problem.get("event_id", "")
        )

    def _opt(self, key: str, default: Any) -> Any:
        return self.entry.options.get(key, default)

    @property
    def _tag_prefix(self) -> str:
        return self.entry.data.get(CONF_TAG) or self.entry.entry_id[-8:]

    def _tag(self, event: ZabbixEvent) -> str:
        """Stable tag per problem, unique per Zabbix source."""
        return f"zabbix:{self._tag_prefix}:{event.event_id}"

    def _notification_id(self, event_id: str) -> str:
        return f"{DOMAIN}_{self._tag_prefix}_{event_id}"

    # --------------------------------------------------------------- storage

    async def async_load(self) -> None:
        data = await self._store.async_load() or {}
        self.problems = dict(data.get("open", {}))
        self._filter = data.get("filter")
        last = data.get("last_received")
        self.last_received = dt_util.parse_datetime(last) if last else None

    def _dump(self) -> dict[str, Any]:
        return {
            "open": self.problems,
            "filter": self._filter,
            "last_received": self.last_received.isoformat() if self.last_received else None,
        }

    async def async_save(self) -> None:
        await self._store.async_save(self._dump())

    def _schedule_save(self) -> None:
        """Write to disk only when something changed, not on every read."""
        snapshot = json.dumps(self._dump(), sort_keys=True)
        if snapshot != self._saved:
            self._saved = snapshot
            self._store.async_delay_save(self._dump, SAVE_DELAY)

    # --------------------------------------------------------------- reading

    async def _async_update_data(self) -> None:
        try:
            await self._async_poll()
        except ZabbixApiError as err:
            if is_auth_error(err):
                raise ConfigEntryAuthFailed(str(err)) from err
            raise UpdateFailed(str(err)) from err
        finally:
            self._schedule_save()

    async def _async_poll(self) -> None:
        """Compare the problem list of Zabbix with the followed problems."""
        min_severity = number(self._opt(OPT_MIN_SEVERITY, 0))
        groups = [str(group) for group in self._opt(OPT_HOST_GROUPS, [])]
        signature = f"{min_severity}|{','.join(sorted(groups))}"
        # First read, or the filter changed: problems that show up now are not news.
        quiet = self._filter != signature

        rows = await fetch_problems(self.api)
        group_ids = await fetch_group_ids(self.api, groups) if groups else None
        hosts = await fetch_trigger_hosts(
            self.api,
            sorted({str(row["objectid"]) for row in rows if not is_resolved(row)}),
            group_ids,
        )

        listed: set[str] = set()
        for row in rows:
            event_id = str(row["eventid"])
            listed.add(event_id)
            known = self.problems.get(event_id)
            if is_resolved(row):
                # A problem that came and went between two reads is not announced.
                if known is not None:
                    await self._async_resolve(event_id, number(row.get("r_clock")))
                continue
            host = hosts.get(str(row["objectid"]))
            visible = (
                host is not None
                and number(row.get("severity")) >= min_severity
                and not number(row.get("suppressed"))
                and not number(row.get("cause_eventid"))
            )
            if known is not None:
                await self._async_change(known, row, host, visible)
            elif visible:
                await self._async_add(row, host, announce=not quiet)

        if missing := [event_id for event_id in self.problems if event_id not in listed]:
            recoveries = await fetch_recoveries(self.api, missing)
            for event_id in missing:
                if event_id in recoveries:
                    await self._async_resolve(event_id, recoveries[event_id])
                else:
                    # Deleted in Zabbix or no longer visible for the token: drop silently.
                    self._forget(event_id)
        self._filter = signature

    async def _async_add(self, row: dict[str, Any], host: str, *, announce: bool) -> None:
        event_id = str(row["eventid"])
        problem = {
            "event_id": event_id,
            "trigger_id": str(row["objectid"]),
            "host": host,
            "name": text(row.get("name")),
            "severity": max(0, min(5, number(row.get("severity")))),
            "opdata": text(row.get("opdata")),
            "acknowledged": bool(number(row.get("acknowledged"))),
            "since": dt_util.utc_from_timestamp(number(row.get("clock"))).isoformat(),
            "ack_id": latest_update_id(row),
            "tags": list(row.get("tags") or []),
        }
        if announce and not await self._async_announce(self._event(KIND_PROBLEM, problem)):
            return  # not stored, so the next read tries again
        self.problems[event_id] = problem

    async def _async_change(
        self, known: dict[str, Any], row: dict[str, Any], host: str | None, visible: bool
    ) -> None:
        seen = known.get("ack_id")  # missing for problems stored by the webhook version
        updates = [
            ack
            for ack in row.get("acknowledges") or []
            if seen is not None and number(ack.get("acknowledgeid")) > seen
        ]
        known.update(
            trigger_id=str(row["objectid"]),
            host=host or known.get("host", ""),
            name=text(row.get("name")) or known.get("name", ""),
            severity=max(0, min(5, number(row.get("severity")))),
            opdata=text(row.get("opdata")),
            acknowledged=bool(number(row.get("acknowledged"))),
            tags=list(row.get("tags") or []),
            hidden=not visible,
        )
        if updates and visible and not known.get("dismissed"):
            actions, comment = describe_updates(updates)
            last = max(updates, key=lambda ack: number(ack.get("acknowledgeid")))
            event = self._event(
                KIND_UPDATE,
                known,
                update_action=actions,
                update_message=comment,
                update_user=await self._async_user_name(last),
            )
            if not await self._async_announce(event):
                return
        known["ack_id"] = latest_update_id(row)

    async def _async_resolve(self, event_id: str, recovered: int) -> None:
        problem = self.problems[event_id]
        if not problem.get("dismissed"):
            since = dt_util.parse_datetime(problem.get("since") or "")
            duration = (
                format_duration(recovered - int(since.timestamp())) if recovered and since else ""
            )
            if not await self._async_announce(
                self._event(KIND_RESOLVED, problem, duration=duration)
            ):
                return
        self.problems.pop(event_id, None)

    def _forget(self, event_id: str) -> None:
        self.problems.pop(event_id, None)
        if self._opt(OPT_PERSISTENT, True):
            persistent_notification.async_dismiss(self.hass, self._notification_id(event_id))

    async def _async_user_name(self, ack: dict[str, Any]) -> str:
        """Who made an update, as far as the token is allowed to know."""
        if name := self._full_name(ack):
            return name
        user_id = str(ack.get("userid") or "")
        if user_id and user_id not in self._users:
            try:
                rows = await self.api.call(
                    "user.get",
                    {"userids": [user_id], "output": ["username", "name", "surname"]},
                )
            except ZabbixApiError:
                rows = []
            self._users[user_id] = self._full_name(rows[0]) if rows else ""
        return self._users.get(user_id, "")

    @staticmethod
    def _full_name(user: dict[str, Any]) -> str:
        full = f"{user.get('name') or ''} {user.get('surname') or ''}".strip()
        return full or str(user.get("username") or "")

    def _event(self, kind: str, problem: dict[str, Any], **extra: str) -> ZabbixEvent:
        return ZabbixEvent(
            kind=kind,
            event_id=problem["event_id"],
            trigger_id=problem.get("trigger_id", ""),
            name=problem.get("name", ""),
            host=problem.get("host", ""),
            severity=problem.get("severity", 0),
            opdata=problem.get("opdata", ""),
            zabbix_url=self.base_url,
            tags=problem.get("tags", []),
            **extra,
        )

    def dismiss(self, event_id: str) -> bool:
        """Hide an open problem until Zabbix resolves it (silent, nothing is sent)."""
        problem = self.open.get(event_id)
        if problem is None:
            return False
        problem["dismissed"] = True
        if self._opt(OPT_PERSISTENT, True):
            persistent_notification.async_dismiss(self.hass, self._notification_id(event_id))
        self._schedule_save()
        self.async_update_listeners()
        return True

    # --------------------------------------------------------------- delivery

    async def _async_announce(self, event: ZabbixEvent) -> bool:
        """Deliver an event. False means: keep the old state and try again."""
        key = f"{event.kind}:{event.event_id}"
        try:
            await self._async_deliver(event)
        except Exception:  # noqa: BLE001 - a failing target must not stop the reading
            attempts = self._attempts.get(key, 0) + 1
            if attempts < MAX_DELIVERY_ATTEMPTS:
                self._attempts[key] = attempts
                _LOGGER.warning(
                    "Delivering Zabbix event %s failed, trying again",
                    event.event_id,
                    exc_info=True,
                )
                return False
            _LOGGER.exception("Giving up on delivering Zabbix event %s", event.event_id)
        self._attempts.pop(key, None)
        self.last_received = dt_util.utcnow()
        self.hass.bus.async_fire(
            EVENT_ZABBIX,
            {
                "entry_id": self.entry.entry_id,
                "kind": event.kind,
                "event_id": event.event_id,
                "host": event.host,
                "name": event.name,
                "severity": event.severity,
                "severity_name": SEVERITY_KEYS[event.severity],
                "opdata": event.opdata,
                "update_action": event.update_action,
                "update_message": event.update_message,
                "tags": event.tags,
                "url": zabbix_link(event),
            },
        )
        return True

    def _center_domain(self) -> str | None:
        """Domain of the installed notification center (new name first), if any."""
        if not self._opt(OPT_USE_CENTER, True):
            return None
        return next(
            (d for d in CENTER_DOMAINS if self.hass.services.has_service(d, CENTER_SERVICE)),
            None,
        )

    async def _async_deliver(self, event: ZabbixEvent) -> None:
        lang = resolve_language(self._opt(OPT_LANGUAGE, "auto"), self.hass.config.language)
        title, message = build_message(event, lang)
        link = zabbix_link(event) if self._opt(OPT_LINK, True) else None

        if center := self._center_domain():
            await self._async_send_center(center, event, lang, title, message, link)
            return

        if self._opt(OPT_PERSISTENT, True):
            notification_id = self._notification_id(event.event_id)
            if event.kind == KIND_RESOLVED:
                persistent_notification.async_dismiss(self.hass, notification_id)
            else:
                persistent_notification.async_create(
                    self.hass, message, title=title, notification_id=notification_id
                )

        await self._async_send_notify(event, title, message, link)

    async def _async_send_center(
        self, center: str, event: ZabbixEvent, lang: str, title: str, message: str, link: str | None
    ) -> None:
        """Hand over to the notification center; recipients are managed there."""
        base: dict[str, Any] = {
            "type": CENTER_TYPE_IDS[event.kind],
            "message": message,
            "title": title,
            "tag": self._tag(event),
            "push": True,
        }
        if link:
            base["link"] = link
        extended = {
            **base,
            "type_name": type_name(event.kind, lang),
            "category": CENTER_CATEGORY,
        }
        # An empty type_icon resets the type to the icon of its category.
        full = {**extended, "type_icon": str(self._opt(OPT_ICON, "") or "").strip()}
        # Older notification centers do not know the optional fields: try the
        # richest payload first and fall back step by step.
        attempts = (full, extended, base)
        for index, payload in enumerate(attempts):
            try:
                await self.hass.services.async_call(
                    center, CENTER_SERVICE, payload, blocking=True
                )
            except vol.Invalid:
                if index == len(attempts) - 1:
                    raise
            else:
                return

    async def _async_send_notify(
        self, event: ZabbixEvent, title: str, message: str, link: str | None
    ) -> None:
        """Standalone mode: push to the notify services chosen in the options."""
        services = self._opt(_NOTIFY_OPTION[event.kind], [])
        if not services:
            return
        data: dict[str, Any] = {"tag": self._tag(event)}
        if link:
            data["url"] = link
            data["clickAction"] = link
        if event.kind == KIND_PROBLEM and event.severity >= URGENT_SEVERITY:
            data["push"] = {"interruption-level": "time-sensitive"}
            data["ttl"] = 0
            data["priority"] = "high"
        for service in services:
            name = service.removeprefix("notify.")
            try:
                await self.hass.services.async_call(
                    "notify",
                    name,
                    {"title": title, "message": message, "data": data},
                    blocking=True,
                )
            except HomeAssistantError as err:
                _LOGGER.warning("Sending to notify.%s failed: %s", name, err)
