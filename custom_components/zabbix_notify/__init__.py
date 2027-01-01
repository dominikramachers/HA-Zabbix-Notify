"""Zabbix Notify: follow the problems of a Zabbix server in Home Assistant."""

from __future__ import annotations

import secrets

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_API_TOKEN, CONF_URL, Platform
from homeassistant.core import HomeAssistant, ServiceCall, callback
from homeassistant.exceptions import ConfigEntryAuthFailed, ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.service import async_register_admin_service
from homeassistant.helpers.storage import Store
from homeassistant.helpers.typing import ConfigType

from .api import ZabbixApi
from .const import (
    ATTR_ENTRY_ID,
    ATTR_EVENT_ID,
    CONF_TAG,
    DOMAIN,
    KEY_APIS,
    OPT_PANEL_ADMIN_ONLY,
    OPT_SHOW_PANEL,
    OPT_ZABBIX_URL,
    SERVICE_DISMISS,
    STORAGE_VERSION,
)
from .hub import ZabbixHub
from .panel import async_set_panel
from .ws import async_register_commands

PLATFORMS = [Platform.SENSOR]

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

type ZabbixConfigEntry = ConfigEntry[ZabbixHub]

DISMISS_SCHEMA = vol.Schema(
    {
        vol.Required(ATTR_EVENT_ID): cv.string,
        vol.Optional(ATTR_ENTRY_ID): cv.string,
    }
)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Register the integration-wide services and websocket commands."""

    async def _dismiss(call: ServiceCall) -> None:
        event_id = call.data[ATTR_EVENT_ID].strip()
        entry_id = call.data.get(ATTR_ENTRY_ID)
        hubs = [
            entry.runtime_data
            for entry in hass.config_entries.async_loaded_entries(DOMAIN)
            if entry_id in (None, entry.entry_id)
        ]
        if not hubs:
            raise ServiceValidationError(
                "No loaded Zabbix Notify source matches",
                translation_domain=DOMAIN,
                translation_key="no_source",
            )
        if not any(hub.dismiss(event_id) for hub in hubs):
            raise ServiceValidationError(
                f"No open problem with event ID {event_id}",
                translation_domain=DOMAIN,
                translation_key="unknown_problem",
                translation_placeholders={"event_id": event_id},
            )

    async_register_admin_service(
        hass, DOMAIN, SERVICE_DISMISS, _dismiss, schema=DISMISS_SCHEMA
    )
    async_register_commands(hass)
    return True


async def async_migrate_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Version 1 received webhooks, version 2 reads the API with the token set back then."""
    if entry.version > 2:
        return False
    if entry.version == 1:
        options = dict(entry.options)
        token = str(options.pop("api_token", "")).strip()
        api_url = str(options.pop("api_url", "")).strip()
        frontend_url = str(options.get(OPT_ZABBIX_URL, "")).strip()
        if not frontend_url:
            # The address Zabbix used to announce with every webhook call
            stored = await Store(
                hass, STORAGE_VERSION, f"{DOMAIN}.{entry.entry_id}"
            ).async_load()
            frontend_url = str((stored or {}).get("zabbix_url") or "")
            if frontend_url:
                options[OPT_ZABBIX_URL] = frontend_url
        data = {
            CONF_URL: api_url or frontend_url,
            CONF_API_TOKEN: token,
            CONF_TAG: str(entry.data.get("webhook_id", ""))[:8] or secrets.token_hex(4),
        }
        hass.config_entries.async_update_entry(entry, data=data, options=options, version=2)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ZabbixConfigEntry) -> bool:
    """Set up one Zabbix source: restore state, read Zabbix, add sensors and dashboard."""
    url = entry.data.get(CONF_URL)
    token = entry.data.get(CONF_API_TOKEN)
    if not url or not token:
        # Starts the dialog that asks for both
        raise ConfigEntryAuthFailed("Zabbix address or API token is missing")

    api = ZabbixApi(hass, url, token)
    hub = ZabbixHub(hass, entry, api)
    await hub.async_load()
    entry.runtime_data = hub
    hass.data.setdefault(DOMAIN, {}).setdefault(KEY_APIS, {})[entry.entry_id] = api

    # Does not fail the setup: while Zabbix is down the sensors are just unavailable.
    await hub.async_refresh()
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    @callback
    def _keep_reading() -> None:
        """A listener of its own: notifications also work with all sensors disabled."""

    entry.async_on_unload(hub.async_add_listener(_keep_reading))
    await async_set_panel(
        hass,
        entry.entry_id,
        entry.options.get(OPT_SHOW_PANEL, True),
        entry.options.get(OPT_PANEL_ADMIN_ONLY, True),
    )
    entry.async_on_unload(entry.add_update_listener(_async_reload))
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ZabbixConfigEntry) -> bool:
    """Unload a source and persist its state."""
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unloaded:
        hass.data.get(DOMAIN, {}).get(KEY_APIS, {}).pop(entry.entry_id, None)
        await entry.runtime_data.async_save()
        await async_set_panel(hass, entry.entry_id, False)
    return unloaded


async def _async_reload(hass: HomeAssistant, entry: ZabbixConfigEntry) -> None:
    """Reload after option or connection changes."""
    await hass.config_entries.async_reload(entry.entry_id)
