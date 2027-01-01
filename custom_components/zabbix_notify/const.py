"""Constants for Zabbix Notify."""

from __future__ import annotations

DOMAIN = "zabbix_notify"
VERSION = "0.5.0"

# Config entry data (next to CONF_URL and CONF_API_TOKEN of Home Assistant)
# Prefix of the notification tags. Migrated sources keep the start of their former webhook ID,
# so problems announced before the switch are still updated in place.
CONF_TAG = "tag_prefix"

# Options
OPT_LANGUAGE = "language"
OPT_USE_CENTER = "use_notification_center"
OPT_PERSISTENT = "persistent_notification"
OPT_LINK = "link_to_zabbix"
OPT_ICON = "icon"
OPT_NOTIFY_PROBLEM = "notify_problem"
OPT_NOTIFY_UPDATE = "notify_update"
OPT_NOTIFY_RESOLVED = "notify_resolved"
OPT_SHOW_PANEL = "show_dashboard"
OPT_PANEL_ADMIN_ONLY = "panel_admin_only"
OPT_ZABBIX_URL = "zabbix_url"
OPT_SCAN_INTERVAL = "scan_interval"
OPT_MIN_SEVERITY = "min_severity"
OPT_HOST_GROUPS = "host_groups"

# Seconds between two reads of the problem list
DEFAULT_SCAN_INTERVAL = 30
MIN_SCAN_INTERVAL = 10
MAX_SCAN_INTERVAL = 600

# A notification that cannot be delivered is tried again with the next reads
MAX_DELIVERY_ATTEMPTS = 5

# Event kinds
KIND_PROBLEM = "problem"
KIND_UPDATE = "update"
KIND_RESOLVED = "resolved"

# Home Assistant bus event fired for every announced Zabbix event
EVENT_ZABBIX = "zabbix_notify_event"

# Zabbix severities 0..5
SEVERITY_KEYS = (
    "not_classified",
    "information",
    "warning",
    "average",
    "high",
    "disaster",
)
# From this severity on, push notifications are marked as time-sensitive
URGENT_SEVERITY = 4

# Optional bridge to the notification center Enhanced Notify (enhanced_notify).
# Its predecessor "DORALAB Notify" (doralab_notify, up to 0.3.x) is still found as a fallback.
CENTER_DOMAINS = ("enhanced_notify", "doralab_notify")
CENTER_SERVICE = "send"
CENTER_CATEGORY = "system"
CENTER_TYPE_IDS = {
    KIND_PROBLEM: "zabbix_problem",
    KIND_UPDATE: "zabbix_update",
    KIND_RESOLVED: "zabbix_resolved",
}

STORAGE_VERSION = 1
SAVE_DELAY = 5
MAX_ATTRIBUTE_PROBLEMS = 50

# Sidebar dashboard (custom panel served by the integration)
PANEL_URL_PATH = "zabbix-notify"
PANEL_ELEMENT = "zabbix-notify-panel"
PANEL_ICON = "mdi:monitor-dashboard"
STATIC_URL = "/zabbix_notify_static"
PANEL_SCRIPT = "zabbix-notify-panel.js"

# Zabbix API clients for the host popups, per config entry (hass.data[DOMAIN])
KEY_APIS = "apis"
# Per config entry: does the dashboard (and its host popups) need an administrator?
KEY_PANEL_ADMIN = "panel_admin"

# Service to hide an open problem in Home Assistant
SERVICE_DISMISS = "dismiss_problem"
ATTR_ENTRY_ID = "entry_id"
ATTR_EVENT_ID = "event_id"
