"""Integration tests: reading problems, state tracking, delivery paths, persistence."""

from __future__ import annotations

from unittest.mock import patch

import pytest
import voluptuous as vol
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_capture_events,
    async_mock_service,
)

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError

from custom_components.zabbix_notify.const import (
    DOMAIN,
    EVENT_ZABBIX,
    OPT_HOST_GROUPS,
    OPT_MIN_SEVERITY,
    OPT_NOTIFY_PROBLEM,
    OPT_SHOW_PANEL,
    OPT_ZABBIX_URL,
    PANEL_URL_PATH,
    SERVICE_DISMISS,
)

DATA = {"url": "https://zabbix.example", "api_token": "unit-test-token", "tag_prefix": "tagprefx"}
OPEN_SENSOR = "sensor.zabbix_open_problems"
LAST_SENSOR = "sensor.zabbix_last_event"


@pytest.fixture
async def setup(hass: HomeAssistant, zabbix):
    """Return a factory that sets up the integration and unloads it afterwards."""
    entries: list[MockConfigEntry] = []

    async def _setup(options: dict | None = None) -> MockConfigEntry:
        entry = MockConfigEntry(
            domain=DOMAIN, title="Zabbix", version=2, data=DATA, options=options or {}
        )
        entry.add_to_hass(hass)
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        entries.append(entry)
        return entry

    yield _setup
    for entry in entries:
        await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()


async def poll(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()


async def test_lifecycle_standalone(hass, zabbix, setup):
    """Problem, update, recovery without a notification center."""
    entry = await setup()
    events = async_capture_events(hass, EVENT_ZABBIX)
    assert hass.states.get(LAST_SENSOR).state == "unknown"

    with patch("custom_components.zabbix_notify.hub.persistent_notification") as persistent:
        zabbix.problem()
        await poll(hass, entry)
        state = hass.states.get(OPEN_SENSOR)
        assert state.state == "1"
        assert state.attributes["by_severity"]["high"] == 1
        assert state.attributes["problems"][0]["host"] == "srv01"
        persistent.async_create.assert_called_once()
        assert persistent.async_create.call_args.kwargs["title"] == "High: srv01"
        notification_id = persistent.async_create.call_args.kwargs["notification_id"]
        assert notification_id == "zabbix_notify_tagprefx_1001"

        await poll(hass, entry)  # nothing changed, nothing is sent again
        assert len(events) == 1

        zabbix.update("1001", 2 + 4, message="Looking")
        await poll(hass, entry)
        assert "Acknowledged, Commented by Dominik" in persistent.async_create.call_args.args[1]

        zabbix.resolve("1001", after=300)
        await poll(hass, entry)
        assert hass.states.get(OPEN_SENSOR).state == "0"
        persistent.async_dismiss.assert_called_once_with(hass, notification_id)
        await poll(hass, entry)  # still listed as recently resolved

    assert [e.data["kind"] for e in events] == ["problem", "update", "resolved"]
    assert events[0].data["severity_name"] == "high"
    assert events[0].data["url"].endswith("tr_events.php?triggerid=77&eventid=1001")
    assert events[1].data["update_message"] == "Looking"
    assert hass.states.get(LAST_SENSOR).state != "unknown"


async def test_open_problems_are_not_announced_on_first_read(hass, zabbix, setup):
    calls = async_mock_service(hass, "enhanced_notify", "send")
    zabbix.problem()
    entry = await setup()
    await poll(hass, entry)
    assert hass.states.get(OPEN_SENSOR).state == "1"
    assert calls == []

    zabbix.resolve("1001")
    await poll(hass, entry)
    assert [c.data["type"] for c in calls] == ["zabbix_resolved"]


async def test_short_blip_is_ignored(hass, zabbix, setup):
    calls = async_mock_service(hass, "enhanced_notify", "send")
    entry = await setup()
    zabbix.problem()
    zabbix.resolve("1001")
    await poll(hass, entry)
    assert calls == []
    assert hass.states.get(OPEN_SENSOR).state == "0"


async def test_center_bridge(hass, zabbix, setup):
    """With enhanced_notify present, one entry per problem is kept via the tag."""
    calls = async_mock_service(hass, "enhanced_notify", "send")
    entry = await setup()
    with patch("custom_components.zabbix_notify.hub.persistent_notification") as persistent:
        zabbix.problem()
        await poll(hass, entry)
        zabbix.update("1001", 8, old=4, new=5)
        await poll(hass, entry)
        zabbix.resolve("1001", after=3720)
        await poll(hass, entry)
        persistent.async_create.assert_not_called()

    assert [c.data["type"] for c in calls] == [
        "zabbix_problem",
        "zabbix_update",
        "zabbix_resolved",
    ]
    assert {c.data["tag"] for c in calls} == {"zabbix:tagprefx:1001"}
    first = calls[0].data
    assert first["push"] is True
    assert first["category"] == "system"
    assert first["type_name"] == "Zabbix: Problem"
    assert first["type_icon"] == ""
    assert first["title"] == "High: srv01"
    assert first["link"].startswith("https://zabbix.example/tr_events.php")
    assert "from High to Disaster" in calls[1].data["message"]
    assert "Duration: 1h 2m" in calls[2].data["message"]


async def test_center_bridge_falls_back_to_former_domain(hass, zabbix, setup):
    calls = async_mock_service(hass, "doralab_notify", "send")
    entry = await setup()
    zabbix.problem()
    await poll(hass, entry)
    assert [c.data["type"] for c in calls] == ["zabbix_problem"]


async def test_center_bridge_prefers_new_domain(hass, zabbix, setup):
    old = async_mock_service(hass, "doralab_notify", "send")
    new = async_mock_service(hass, "enhanced_notify", "send")
    entry = await setup()
    zabbix.problem()
    await poll(hass, entry)
    assert len(new) == 1 and old == []


async def test_center_bridge_falls_back_for_older_center(hass, zabbix, setup):
    strict = vol.Schema(
        {
            vol.Required("type"): str,
            vol.Required("message"): str,
            vol.Optional("title"): str,
            vol.Optional("tag"): str,
            vol.Optional("link"): str,
            vol.Optional("push"): bool,
        }
    )
    calls = async_mock_service(hass, "enhanced_notify", "send", schema=strict)
    entry = await setup({"icon": "/local/zabbix.png"})
    zabbix.problem()
    await poll(hass, entry)
    assert len(calls) == 1
    assert "category" not in calls[0].data and "type_icon" not in calls[0].data


async def test_center_gets_icon_and_can_be_disabled(hass, zabbix, setup):
    calls = async_mock_service(hass, "enhanced_notify", "send")
    entry = await setup({"icon": "/local/zabbix.png"})
    zabbix.problem()
    await poll(hass, entry)
    assert calls[0].data["type_icon"] == "/local/zabbix.png"

    hass.config_entries.async_update_entry(entry, options={"use_notification_center": False})
    await hass.async_block_till_done()
    with patch("custom_components.zabbix_notify.hub.persistent_notification") as persistent:
        zabbix.problem("1002", trigger="78")
        await poll(hass, entry)
        persistent.async_create.assert_called_once()
    assert len(calls) == 1


async def test_notify_services_standalone(hass, zabbix, setup):
    pushes = async_mock_service(hass, "notify", "mobile_app_test")
    entry = await setup(
        {OPT_NOTIFY_PROBLEM: ["notify.mobile_app_test"], "persistent_notification": False}
    )
    zabbix.problem()
    await poll(hass, entry)
    assert pushes[0].data["title"] == "High: srv01"
    assert pushes[0].data["data"]["push"] == {"interruption-level": "time-sensitive"}

    zabbix.resolve("1001")  # no services chosen for resolved
    zabbix.problem("1002", trigger="78", severity=2)
    await poll(hass, entry)
    assert len(pushes) == 2
    assert "push" not in pushes[1].data["data"]


async def test_failed_delivery_is_tried_again(hass, zabbix, setup):
    attempts = []

    async def _send(call):
        attempts.append(call)
        if len(attempts) == 1:
            raise HomeAssistantError("center is busy")

    hass.services.async_register("enhanced_notify", "send", _send)
    entry = await setup()
    events = async_capture_events(hass, EVENT_ZABBIX)
    zabbix.problem()
    await poll(hass, entry)
    await poll(hass, entry)
    await poll(hass, entry)
    assert len(attempts) == 2
    assert len(events) == 1
    assert hass.states.get(OPEN_SENSOR).state == "1"


# ------------------------------------------------------------------ filters


@pytest.mark.parametrize(
    "extra",
    [{"suppressed": "1"}, {"cause_eventid": "5"}, {"trigger": "999"}],
    ids=["suppressed", "symptom", "unmonitored"],
)
async def test_invisible_problems_are_left_out(hass, zabbix, setup, extra):
    calls = async_mock_service(hass, "enhanced_notify", "send")
    entry = await setup()
    zabbix.problem(**extra)
    await poll(hass, entry)
    assert calls == []
    assert hass.states.get(OPEN_SENSOR).state == "0"


async def test_maintenance_hides_and_returns_without_new_push(hass, zabbix, setup):
    calls = async_mock_service(hass, "enhanced_notify", "send")
    entry = await setup()
    row = zabbix.problem()
    await poll(hass, entry)
    row["suppressed"] = "1"
    await poll(hass, entry)
    assert hass.states.get(OPEN_SENSOR).state == "0"
    row["suppressed"] = "0"
    await poll(hass, entry)
    assert hass.states.get(OPEN_SENSOR).state == "1"
    assert len(calls) == 1


async def test_minimum_severity(hass, zabbix, setup):
    calls = async_mock_service(hass, "enhanced_notify", "send")
    entry = await setup({OPT_MIN_SEVERITY: "4"})
    zabbix.problem(severity=2)
    zabbix.problem("1002", trigger="78", severity=5)
    await poll(hass, entry)
    assert [c.data["tag"] for c in calls] == ["zabbix:tagprefx:1002"]


async def test_host_group_filter_includes_subgroups(hass, zabbix, setup):
    entry = await setup({OPT_HOST_GROUPS: ["1"]})
    zabbix.problem()  # srv01 is in DORALAB/Home
    zabbix.problem("1002", trigger="78")  # srv02 is in Other
    await poll(hass, entry)
    assert hass.states.get(OPEN_SENSOR).attributes["affected_hosts"] == ["srv01"]


async def test_changed_filter_does_not_flood(hass, zabbix, setup):
    calls = async_mock_service(hass, "enhanced_notify", "send")
    entry = await setup({OPT_MIN_SEVERITY: "4"})
    zabbix.problem(severity=2)
    await poll(hass, entry)
    hass.config_entries.async_update_entry(entry, options={})
    await hass.async_block_till_done()
    assert hass.states.get(OPEN_SENSOR).state == "1"
    assert calls == []


# ------------------------------------------------------------------ outages


async def test_resolved_while_home_assistant_was_away(hass, zabbix, setup):
    calls = async_mock_service(hass, "enhanced_notify", "send")
    entry = await setup()
    zabbix.problem()
    await poll(hass, entry)
    await hass.config_entries.async_unload(entry.entry_id)
    zabbix.resolve("1001", listed=False)
    zabbix.problem("1002", trigger="78")
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert [c.data["type"] for c in calls] == [
        "zabbix_problem",
        "zabbix_resolved",
        "zabbix_problem",
    ] or sorted(c.data["type"] for c in calls[1:]) == ["zabbix_problem", "zabbix_resolved"]
    assert hass.states.get(OPEN_SENSOR).state == "1"


async def test_deleted_problem_is_dropped_silently(hass, zabbix, setup):
    calls = async_mock_service(hass, "enhanced_notify", "send")
    entry = await setup()
    zabbix.problem()
    await poll(hass, entry)
    zabbix.rows.clear()
    zabbix.events.clear()
    await poll(hass, entry)
    assert hass.states.get(OPEN_SENSOR).state == "0"
    assert len(calls) == 1


async def test_unreachable_zabbix_keeps_the_state(hass, zabbix, setup):
    calls = async_mock_service(hass, "enhanced_notify", "send")
    entry = await setup()
    zabbix.problem()
    await poll(hass, entry)
    zabbix.error = "Zabbix API not reachable: timeout"
    await poll(hass, entry)
    assert hass.states.get(OPEN_SENSOR).state == "unavailable"
    assert hass.states.get(LAST_SENSOR).state != "unavailable"
    zabbix.error = None
    await poll(hass, entry)
    assert hass.states.get(OPEN_SENSOR).state == "1"
    assert len(calls) == 1


async def test_refused_token_starts_reauth(hass, zabbix, setup):
    entry = await setup()
    zabbix.error = "Not authorized."
    await poll(hass, entry)
    flows = hass.config_entries.flow.async_progress()
    assert [f["step_id"] for f in flows] == ["reauth_confirm"]


# ------------------------------------------------------------------ migration


async def test_migration_from_webhook_version(hass, hass_storage, zabbix):
    calls = async_mock_service(hass, "enhanced_notify", "send")
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Zabbix",
        version=1,
        entry_id="oldentry",
        data={"webhook_id": "whtest0123456789", "token": "old"},
        options={"api_token": "t", "api_url": "", "language": "de"},
    )
    hass_storage[f"{DOMAIN}.oldentry"] = {
        "version": 1,
        "key": f"{DOMAIN}.oldentry",
        "data": {
            "open": {
                "1001": {
                    "event_id": "1001",
                    "trigger_id": "77",
                    "host": "srv01",
                    "name": "High CPU",
                    "severity": 4,
                    "since": "2027-01-01T00:00:00+00:00",
                }
            },
            "resolved": {},
            "zabbix_url": "https://front.example",
        },
    }
    zabbix.problem()
    zabbix.update("1001", 2)  # happened before the switch, not news
    zabbix.problem("1002", trigger="78")
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    assert entry.version == 2
    assert dict(entry.data) == {
        "url": "https://front.example",
        "api_token": "t",
        "tag_prefix": "whtest01",
    }
    assert entry.options == {"language": "de", OPT_ZABBIX_URL: "https://front.example"}
    assert hass.states.get(OPEN_SENSOR).state == "2"
    assert calls == []
    await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()


async def test_migration_without_token_asks_for_it(hass, zabbix):
    entry = MockConfigEntry(
        domain=DOMAIN, title="Zabbix", version=1, data={"webhook_id": "wh", "token": "old"}
    )
    entry.add_to_hass(hass)
    assert not await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    flows = hass.config_entries.flow.async_progress()
    assert [f["step_id"] for f in flows] == ["reauth_confirm"]


# ------------------------------------------------------------------ dashboard data


async def test_sensor_exposes_dashboard_data(hass, zabbix, setup):
    entry = await setup({"persistent_notification": False})
    zabbix.problem()
    zabbix.problem("1002", trigger="78", severity=2)
    zabbix.update("1001", 2)
    await poll(hass, entry)

    attrs = hass.states.get(OPEN_SENSOR).attributes
    assert attrs["affected_hosts"] == ["srv01", "srv02"]
    assert attrs["zabbix_url"] == "https://zabbix.example"
    assert attrs["problems_url"] == "https://zabbix.example/zabbix.php?action=problem.view"
    first, second = attrs["problems"]  # most severe first
    assert first["event_id"] == "1001" and first["acknowledged"] is True
    assert first["url"] == "https://zabbix.example/tr_events.php?triggerid=77&eventid=1001"
    assert second["acknowledged"] is False


async def test_configured_zabbix_url_is_used_for_links(hass, zabbix, setup):
    entry = await setup({OPT_ZABBIX_URL: "https://public.example"})
    zabbix.problem()
    await poll(hass, entry)
    attrs = hass.states.get(OPEN_SENSOR).attributes
    assert attrs["problems"][0]["url"].startswith("https://public.example/tr_events.php")


async def test_big_attributes_are_not_recorded():
    from custom_components.zabbix_notify.sensor import OpenProblemsSensor

    assert {"problems", "affected_hosts"} <= set(OpenProblemsSensor._unrecorded_attributes)


# ------------------------------------------------------------------ dismiss service


async def test_dismiss_hides_until_resolved(hass, zabbix, setup):
    calls = async_mock_service(hass, "enhanced_notify", "send")
    entry = await setup()
    zabbix.problem()
    zabbix.problem("1002", trigger="78")
    await poll(hass, entry)

    await hass.services.async_call(DOMAIN, SERVICE_DISMISS, {"event_id": " 1001 "}, blocking=True)
    await hass.async_block_till_done()
    assert hass.states.get(OPEN_SENSOR).state == "1"

    zabbix.update("1001", 2)
    await poll(hass, entry)
    zabbix.resolve("1001")
    await poll(hass, entry)
    assert len(calls) == 2  # only the two problems themselves
    assert hass.states.get(OPEN_SENSOR).state == "1"


async def test_dismiss_unknown_problem_raises(hass, setup):
    await setup()
    with pytest.raises(ServiceValidationError) as err:
        await hass.services.async_call(
            DOMAIN, SERVICE_DISMISS, {"event_id": "nope"}, blocking=True
        )
    assert err.value.translation_key == "unknown_problem"


async def test_dismiss_unknown_entry_raises(hass, setup):
    await setup()
    with pytest.raises(ServiceValidationError) as err:
        await hass.services.async_call(
            DOMAIN,
            SERVICE_DISMISS,
            {"event_id": "1001", "entry_id": "does-not-exist"},
            blocking=True,
        )
    assert err.value.translation_key == "no_source"


async def test_dismiss_requires_event_id(hass, setup):
    await setup()
    with pytest.raises(vol.Invalid):
        await hass.services.async_call(DOMAIN, SERVICE_DISMISS, {}, blocking=True)


# ------------------------------------------------------------------ sidebar panel


def _panel_registered(hass) -> bool:
    return PANEL_URL_PATH in hass.data.get("frontend_panels", {})


async def test_panel_is_registered_and_removed(hass, setup):
    entry = await setup()
    assert _panel_registered(hass)
    panel = hass.data["frontend_panels"][PANEL_URL_PATH]
    assert panel.require_admin is True
    assert panel.sidebar_title == "Zabbix"

    await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    assert not _panel_registered(hass)


async def test_panel_can_be_switched_off(hass, setup):
    entry = await setup({OPT_SHOW_PANEL: False})
    assert not _panel_registered(hass)

    hass.config_entries.async_update_entry(entry, options={OPT_SHOW_PANEL: True})
    await hass.async_block_till_done()
    assert _panel_registered(hass)


async def test_panel_script_is_served(hass, hass_client, setup):
    await setup()
    client = await hass_client()
    response = await client.get("/zabbix_notify_static/zabbix-notify-panel.js")
    assert response.status == 200
    assert "zabbix-notify-panel" in await response.text()
