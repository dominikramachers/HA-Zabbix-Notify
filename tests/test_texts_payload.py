"""Unit tests for message texts and the description of Zabbix updates."""

from __future__ import annotations

from custom_components.zabbix_notify.api import ZabbixApiError
from custom_components.zabbix_notify.payload import ZabbixEvent
from custom_components.zabbix_notify.problems import (
    describe_updates,
    format_duration,
    is_auth_error,
)
from custom_components.zabbix_notify.texts import (
    build_message,
    event_link,
    normalize_base_url,
    problems_link,
    resolve_language,
    severity_name,
    type_name,
    zabbix_link,
)


def test_resolve_language():
    assert resolve_language("de", "en") == "de"
    assert resolve_language("auto", "de-AT") == "de"
    assert resolve_language(None, "fr") == "en"


def test_severity_names():
    assert severity_name(4, "de") == "Hoch"
    assert severity_name(5, "en") == "Disaster"
    assert severity_name(99, "en") == "Disaster"


def test_problem_text_german():
    event = ZabbixEvent(
        kind="problem", event_id="1", name="CPU hoch", host="srv01", severity=4,
        opdata="Last: 9.1",
    )
    title, message = build_message(event, "de")
    assert title == "Hoch: srv01"
    assert message == "CPU hoch\nLast: 9.1"


def test_update_text_translates_actions():
    actions, comment = describe_updates(
        [
            {
                "acknowledgeid": "2",
                "action": "10",
                "message": "Looking into it",
                "old_severity": "3",
                "new_severity": "4",
            }
        ]
    )
    assert actions == "acknowledged, changed severity from Average to High"
    event = ZabbixEvent(
        kind="update", event_id="1", name="CPU high", host="srv01",
        update_action=actions, update_user="Dominik", update_message=comment,
    )
    title, message = build_message(event, "de")
    assert title == "Aktualisiert: srv01"
    assert message.splitlines() == [
        "CPU high",
        "Bestätigt, Schweregrad von Durchschnitt auf Hoch geändert von Dominik",
        "Kommentar: Looking into it",
    ]


def test_resolved_text():
    event = ZabbixEvent(kind="resolved", event_id="1", name="CPU high", host="srv01", duration="5m")
    assert build_message(event, "en") == ("Resolved: srv01", "CPU high\nDuration: 5m")
    assert build_message(event, "de")[0] == "Behoben: srv01"


def test_missing_host_still_gives_title():
    event = ZabbixEvent(kind="resolved", event_id="1", name="x")
    assert build_message(event, "de")[0] == "Behoben"


def test_type_names():
    assert type_name("update", "de") == "Zabbix: Problem aktualisiert"
    assert type_name("resolved", "en") == "Zabbix: Problem resolved"


def test_format_duration():
    assert format_duration(45) == "45s"
    assert format_duration(300) == "5m"
    assert format_duration(90_000) == "1d 1h"


def test_auth_errors():
    assert is_auth_error(ZabbixApiError("Not authorized."))
    assert is_auth_error(ZabbixApiError("API token expired."))
    assert not is_auth_error(ZabbixApiError("Zabbix API not reachable: timeout"))


def test_links():
    event = ZabbixEvent(
        kind="problem", event_id="9", trigger_id="3", zabbix_url="https://z.example/"
    )
    assert zabbix_link(event) == "https://z.example/tr_events.php?triggerid=3&eventid=9"
    assert event_link("", "3", "9") is None
    assert problems_link("") is None
    assert normalize_base_url(" https://z.example/zabbix/ ") == "https://z.example/zabbix"
    assert normalize_base_url("ftp://z.example") == ""
