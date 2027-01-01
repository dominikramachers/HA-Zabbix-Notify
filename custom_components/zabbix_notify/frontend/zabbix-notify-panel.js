/*
 * Zabbix Notify dashboard (sidebar panel).
 *
 * Plain web component without dependencies. Views:
 *  - Problems: the "open problems" sensor of every configured Zabbix source.
 *  - Hosts / Devices: every Zabbix host from a sensor whose attribute `result` is the list
 *    returned by the Zabbix API (hostid, host, name, status, maintenance_status). Hosts whose
 *    technical name starts with "ha-" are treated as smart-home devices (auto-created by a
 *    Home Assistant discovery), all others as servers and network gear. A click on a host
 *    opens a popup with its values and charts (zabbix-host-popup.js, needs the API token).
 *  - Batteries: every Home Assistant battery sensor, lowest first (mobile app devices skipped).
 * Hosts and batteries are optional: without the host sensor only the problem view is shown.
 * All colours come from Home Assistant theme variables, so light and dark mode apply.
 * Mobile: layout adapts below 560 px (compact header, full-width buttons, icon-over-label view
 * bar, stacked confirm dialog), touch targets are at least 44 px on touch devices and the
 * safe-area insets of phones (notch, home indicator) are respected.
 */

const LOGO_URL = new URL("zabbix.png", import.meta.url).href;
// The popup is loaded on first use, with the same cache-busting query as this file.
const POPUP_URL = new URL(`zabbix-host-popup.js${new URL(import.meta.url).search}`, import.meta.url).href;

const SEVERITIES = [
  "not_classified",
  "information",
  "warning",
  "average",
  "high",
  "disaster",
];

// Standard Zabbix severity colours.
const SEVERITY_COLORS = {
  not_classified: "#97AAB3",
  information: "#7499FF",
  warning: "#FFC859",
  average: "#FFA059",
  high: "#E97659",
  disaster: "#E45959",
};

const COLOR_MAINT = "#5B8DEF";
const BATTERY_LOW = 15; // same threshold as the Zabbix trigger
const BATTERY_WARN = 30;

const TEXTS = {
  de: {
    title: "Zabbix",
    open_problems: "Offene Probleme",
    hosts: "Betroffene Hosts",
    last_event: "Letztes Ereignis",
    never: "noch keins",
    all_good: "Alles in Ordnung",
    highest: "Höchster Schweregrad: {severity}",
    none_title: "Keine offenen Probleme",
    none_text: "Zabbix meldet aktuell nichts.",
    open_zabbix: "Zabbix öffnen",
    open_problems_zabbix: "Alle Probleme in Zabbix",
    open_event: "In Zabbix öffnen",
    all: "Alle",
    since: "seit {time}",
    just_now: "gerade eben",
    ago: "vor {time}",
    acknowledged: "Bestätigt",
    dismiss: "Als erledigt entfernen",
    dismiss_ask: "Nur aus Home Assistant entfernen? In Zabbix ändert sich nichts.",
    dismiss_yes: "Entfernen",
    dismiss_no: "Abbrechen",
    dismiss_failed: "Entfernen fehlgeschlagen: {error}",
    more: "und {n} weitere Probleme – alle in Zabbix ansehen",
    no_source_title: "Keine Zabbix-Quelle gefunden",
    no_source_text:
      "Richte die Integration „Zabbix Notify“ ein oder lade sie neu, damit hier Probleme erscheinen.",
    unavailable: "Der Sensor ist gerade nicht verfügbar.",
    unavailable_sub: "Der aktuelle Stand aus Zabbix ist unbekannt.",
    unknown: "Unbekannt",
    d: "Tag",
    ds: "Tage",
    h: "Std.",
    min: "Min.",
    hero_n: "{n} offene Probleme",
    hero_1: "1 offenes Problem",
    hero_sub: "{ok} von {total} Hosts ohne Problem",
    view_problems: "Probleme",
    view_hosts: "Hosts",
    view_devices: "Smarthome",
    view_batteries: "Batterien",
    hosts_total: "Hosts",
    hosts_ok: "In Ordnung",
    hosts_problem: "Mit Problem",
    hosts_maint: "Wartung",
    hosts_disabled: "Deaktiviert",
    servers: "Server & Netzwerk",
    devices: "Smarthome-Geräte",
    devices_note: "Entstehen automatisch aus Home Assistant",
    state_ok: "In Ordnung",
    state_problem: "Problem",
    state_maint: "Wartung",
    state_disabled: "Deaktiviert",
    n_problems: "{n} Probleme",
    n_problem: "1 Problem",
    no_hosts_title: "Keine Hosts gefunden",
    no_hosts_text: "Der Host-Sensor liefert aktuell keine Daten.",
    no_match: "Keine Einträge für diesen Filter.",
    batt_title: "Batteriestand",
    batt_note: "Zabbix meldet unter {n} %. Mobilgeräte sind ausgenommen.",
    batt_none: "Keine Batteriesensoren gefunden.",
    sev_group: "Probleme nach Schwere",
    open_details: "Details öffnen",
    popup_failed: "Das Popup konnte nicht geladen werden.",
    cat: {
      light: "Lichtschalter",
      thermo: "Thermostate",
      voice: "Sprachassistenten",
      plug: "Steckdosen",
      lamp: "Beleuchtung",
      home: "Haushalt",
      sensor: "Sensoren",
      camera: "Kameras",
      other: "Sonstiges",
    },
    severity: {
      not_classified: "Nicht klassifiziert",
      information: "Information",
      warning: "Warnung",
      average: "Durchschnitt",
      high: "Hoch",
      disaster: "Katastrophe",
    },
  },
  en: {
    title: "Zabbix",
    open_problems: "Open problems",
    hosts: "Affected hosts",
    last_event: "Last event",
    never: "none yet",
    all_good: "All clear",
    highest: "Highest severity: {severity}",
    none_title: "No open problems",
    none_text: "Zabbix currently reports nothing.",
    open_zabbix: "Open Zabbix",
    open_problems_zabbix: "All problems in Zabbix",
    open_event: "Open in Zabbix",
    all: "All",
    since: "for {time}",
    just_now: "just now",
    ago: "{time} ago",
    acknowledged: "Acknowledged",
    dismiss: "Remove as resolved",
    dismiss_ask: "Remove from Home Assistant only? Nothing changes in Zabbix.",
    dismiss_yes: "Remove",
    dismiss_no: "Cancel",
    dismiss_failed: "Removing failed: {error}",
    more: "and {n} more problems – view all in Zabbix",
    no_source_title: "No Zabbix source found",
    no_source_text:
      "Set up or reload the “Zabbix Notify” integration so that problems show up here.",
    unavailable: "The sensor is currently unavailable.",
    unavailable_sub: "The current state in Zabbix is unknown.",
    unknown: "Unknown",
    d: "day",
    ds: "days",
    h: "h",
    min: "min",
    hero_n: "{n} open problems",
    hero_1: "1 open problem",
    hero_sub: "{ok} of {total} hosts without problems",
    view_problems: "Problems",
    view_hosts: "Hosts",
    view_devices: "Smart home",
    view_batteries: "Batteries",
    hosts_total: "Hosts",
    hosts_ok: "OK",
    hosts_problem: "With problem",
    hosts_maint: "Maintenance",
    hosts_disabled: "Disabled",
    servers: "Servers & network",
    devices: "Smart-home devices",
    devices_note: "Created automatically from Home Assistant",
    state_ok: "OK",
    state_problem: "Problem",
    state_maint: "Maintenance",
    state_disabled: "Disabled",
    n_problems: "{n} problems",
    n_problem: "1 problem",
    no_hosts_title: "No hosts found",
    no_hosts_text: "The host sensor currently returns no data.",
    no_match: "No entries for this filter.",
    batt_title: "Battery level",
    batt_note: "Zabbix alerts below {n} %. Mobile devices are excluded.",
    batt_none: "No battery sensors found.",
    sev_group: "Problems by severity",
    open_details: "Open details",
    popup_failed: "The popup could not be loaded.",
    cat: {
      light: "Light switches",
      thermo: "Thermostats",
      voice: "Voice assistants",
      plug: "Sockets",
      lamp: "Lighting",
      home: "Household",
      sensor: "Sensors",
      camera: "Cameras",
      other: "Other",
    },
    severity: {
      not_classified: "Not classified",
      information: "Information",
      warning: "Warning",
      average: "Average",
      high: "High",
      disaster: "Disaster",
    },
  },
};

const ICONS = {
  open: "mdi:open-in-new",
  close: "mdi:close",
  check: "mdi:check-circle",
  alert: "mdi:alert-circle-outline",
  server: "mdi:server",
  clock: "mdi:clock-outline",
  ack: "mdi:check",
  views: {
    problems: "mdi:alert-decagram-outline",
    hosts: "mdi:server-network",
    devices: "mdi:home-automation",
    batteries: "mdi:battery-heart-variant",
  },
};

// Icon and category of a host, guessed from its name (German and English keywords).
const ICON_RULES = [
  [/lichtschalter|light ?switch/i, "mdi:light-switch"],
  [/thermostat/i, "mdi:radiator"],
  [/echo|alexa/i, "mdi:amazon-alexa"],
  [/steckdose|socket|plug/i, "mdi:power-socket-eu"],
  [/stehlampe|lamp|licht/i, "mdi:floor-lamp"],
  [/futter|feeder/i, "mdi:cat"],
  [/sauger|vacuum/i, "mdi:robot-vacuum"],
  [/ventilator|fan/i, "mdi:ceiling-fan"],
  [/kamera|camera|cam\d/i, "mdi:cctv"],
  [/k[üu]hlschrank|fridge/i, "mdi:fridge-outline"],
  [/klima|climate|temperatur/i, "mdi:thermometer"],
  [/gegensprech|intercom|doorbell|klingel/i, "mdi:doorbell-video"],
  [/kiosk|tablet/i, "mdi:tablet-dashboard"],
  [/iometer|meter|zähler/i, "mdi:meter-electric-outline"],
  [/pve|proxmox/i, "mdi:server"],
  [/dns|adguard/i, "mdi:dns-outline"],
  [/zabbix|mon\d/i, "mdi:monitor-eye"],
  [/ucdr|udr|unifi|gw\d|gateway|edge|fritz|switch|router/i, "mdi:router-network"],
  [/storage|nas|synology/i, "mdi:harddisk"],
  [/ass\d|home ?assistant/i, "mdi:home-assistant"],
];
const CATEGORY_RULES = [
  [/lichtschalter|light ?switch/i, "light"],
  [/thermostat/i, "thermo"],
  [/echo|alexa/i, "voice"],
  [/steckdose|socket|plug/i, "plug"],
  [/stehlampe|lamp/i, "lamp"],
  [/futter|feeder|sauger|vacuum|ventilator|fan/i, "home"],
  [/kamera|camera|cam\d/i, "camera"],
  [/klima|k[üu]hlschrank|gegensprech|iometer|kiosk|sensor|meter/i, "sensor"],
];
const CATEGORY_ORDER = ["light", "thermo", "voice", "plug", "lamp", "home", "sensor", "camera", "other"];
const CATEGORY_ICONS = {
  light: "mdi:light-switch",
  thermo: "mdi:radiator",
  voice: "mdi:amazon-alexa",
  plug: "mdi:power-socket-eu",
  lamp: "mdi:floor-lamp",
  home: "mdi:home-heart",
  sensor: "mdi:access-point",
  camera: "mdi:cctv",
  other: "mdi:devices",
};

const hostIcon = (name, fallback) =>
  (ICON_RULES.find(([re]) => re.test(name)) || [null, fallback])[1];
const hostCategory = (name) => (CATEGORY_RULES.find(([re]) => re.test(name)) || [null, "other"])[1];

const CSS = `
:host {
  display: block;
  min-height: 100%;
  box-sizing: border-box;
  background: var(--primary-background-color);
  color: var(--primary-text-color);
  -webkit-text-size-adjust: 100%;
  text-size-adjust: 100%;
  -webkit-tap-highlight-color: transparent;
  --zx-radius: var(--ha-card-border-radius, 18px);
  --zx-card: var(--ha-card-background, var(--card-background-color, #fff));
  --zx-border: var(--ha-card-border-color, var(--divider-color, rgba(127, 127, 127, 0.25)));
  --zx-border-width: var(--ha-card-border-width, 1px);
  --zx-shadow: var(--ha-card-box-shadow, var(--dl-shadow, 0 3px 12px rgba(17, 24, 39, 0.08)));
  --zx-muted: var(--secondary-text-color);
  --zx-ok: var(--success-color, #43a047);
  --zx-accent: var(--primary-color, #03a9f4);
  --zx-safe-l: var(--safe-area-inset-left, env(safe-area-inset-left, 0px));
  --zx-safe-r: var(--safe-area-inset-right, env(safe-area-inset-right, 0px));
  --zx-safe-b: var(--safe-area-inset-bottom, env(safe-area-inset-bottom, 0px));
}
* { box-sizing: border-box; }
.bar {
  position: sticky; top: 0; z-index: 2;
  display: flex; align-items: center; gap: 12px;
  height: var(--header-height, 56px);
  padding: 0 calc(16px + var(--zx-safe-r)) 0 calc(16px + var(--zx-safe-l));
  background: var(--app-header-background-color, var(--primary-color));
  color: var(--app-header-text-color, var(--text-primary-color, #fff));
}
.bar img { width: 28px; height: 28px; border-radius: 7px; display: block; flex: none; }
.bar h1 { margin: 0; font-size: 20px; font-weight: 500; line-height: 1; }
.bar .source {
  margin-left: auto; opacity: 0.8; font-size: 14px; min-width: 0;
  overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
}
main {
  max-width: 1200px; margin: 0 auto; display: grid; gap: 16px;
  padding: 16px calc(16px + var(--zx-safe-r)) calc(16px + var(--zx-safe-b)) calc(16px + var(--zx-safe-l));
}
.card {
  background: var(--zx-card);
  border: var(--zx-border-width) solid var(--zx-border);
  border-radius: var(--zx-radius);
  box-shadow: var(--zx-shadow);
}
.tabs { display: flex; flex-wrap: wrap; gap: 8px; }
.tab, .chip {
  font: inherit; color: inherit; cursor: pointer;
  border: 1px solid var(--zx-border); background: var(--zx-card);
  border-radius: 999px; padding: 6px 14px; line-height: 1.2;
  display: inline-flex; align-items: center; gap: 8px;
}
.tab[aria-pressed="true"], .chip[aria-pressed="true"] {
  background: color-mix(in srgb, var(--zx-accent) 16%, var(--zx-card));
  border-color: var(--zx-accent);
}
.chip .dot { width: 10px; height: 10px; border-radius: 50%; background: var(--c, var(--zx-muted)); }
.chip .n { font-variant-numeric: tabular-nums; color: var(--zx-muted); }
button:focus-visible, a:focus-visible, .hcard[data-host]:focus-visible { outline: 2px solid var(--zx-accent); outline-offset: 2px; }

/* hero: overall status */
.hero {
  position: relative; overflow: hidden; display: flex; align-items: center; gap: 18px; flex-wrap: wrap;
  padding: 20px 22px;
  background:
    radial-gradient(circle at 12% 0%, color-mix(in srgb, var(--c) 30%, transparent), transparent 55%),
    linear-gradient(135deg, color-mix(in srgb, var(--c) 14%, var(--zx-card)), var(--zx-card));
}
.hero .orb {
  width: 64px; height: 64px; flex: none; border-radius: 20px; display: grid; place-items: center;
  background: color-mix(in srgb, var(--c) 22%, transparent); color: var(--c);
  box-shadow: inset 0 0 0 1px color-mix(in srgb, var(--c) 35%, transparent);
}
.hero .orb ha-icon { --mdc-icon-size: 34px; }
.hero .txt { min-width: 0; flex: 1 1 240px; }
.hero h2 { margin: 0; font-size: 24px; font-weight: 650; line-height: 1.2; }
.hero p { margin: 4px 0 0; color: var(--zx-muted); font-size: 14px; }
.hero .links { display: flex; gap: 8px; flex-wrap: wrap; }

/* view switcher */
.views {
  display: flex; gap: 4px; padding: 4px; overflow-x: auto; width: fit-content; max-width: 100%;
  background: color-mix(in srgb, var(--primary-text-color) 6%, transparent);
  border-radius: 999px; scrollbar-width: none;
}
.views::-webkit-scrollbar { display: none; }
.view {
  font: inherit; color: var(--zx-muted); cursor: pointer; border: none; background: transparent;
  padding: 8px 16px; border-radius: 999px; display: inline-flex; align-items: center; gap: 8px;
  white-space: nowrap; font-weight: 500; position: relative;
}
.view ha-icon { --mdc-icon-size: 20px; }
.view[aria-pressed="true"] {
  background: var(--zx-card); color: var(--primary-text-color);
  box-shadow: 0 1px 4px rgba(0, 0, 0, 0.14);
}
.view .badge-n {
  min-width: 20px; padding: 0 6px; border-radius: 999px; font-size: 12px; line-height: 20px;
  background: var(--c); color: #fff; text-align: center; font-variant-numeric: tabular-nums;
}

.kpis { display: grid; gap: 16px; grid-template-columns: repeat(3, minmax(0, 1fr)); }
.kpi { position: relative; padding: 16px 18px 16px 22px; overflow: hidden; min-width: 0; }
.kpi::before {
  content: ""; position: absolute; inset: 0 auto 0 0; width: 6px;
  background: var(--c, var(--zx-muted));
}
.kpi .label {
  display: flex; align-items: center; gap: 6px;
  color: var(--zx-muted); font-size: 13px; letter-spacing: 0.02em;
}
.kpi .label ha-icon { --mdc-icon-size: 18px; }
.kpi .value {
  font-size: 34px; font-weight: 600; line-height: 1.15; margin-top: 6px;
  font-variant-numeric: tabular-nums;
}
.kpi .value.text { font-size: 22px; line-height: 1.4; margin-top: 8px; }
.kpi .note { color: var(--zx-muted); font-size: 13px; margin-top: 4px; overflow-wrap: anywhere; }
.btn {
  font: inherit; text-decoration: none; cursor: pointer; text-align: center;
  display: inline-flex; align-items: center; justify-content: center; gap: 8px;
  padding: 9px 14px; border-radius: 12px; border: 1px solid var(--zx-border);
  color: var(--primary-text-color); background: var(--zx-card);
}
.btn.primary { background: var(--zx-accent); border-color: var(--zx-accent); color: var(--text-primary-color, #fff); }
.btn ha-icon { --mdc-icon-size: 18px; }
.btn:hover { filter: brightness(0.96); }

.filters { display: flex; flex-wrap: wrap; gap: 8px; }

.list { list-style: none; margin: 0; padding: 0; overflow: hidden; }
.row {
  position: relative; display: grid; grid-template-columns: minmax(0, 1fr) auto; gap: 12px;
  padding: 14px 16px 14px 22px; align-items: start;
  background: color-mix(in srgb, var(--c) 7%, transparent);
}
.row + .row { border-top: 1px solid var(--zx-border); }
.row::before { content: ""; position: absolute; inset: 0 auto 0 0; width: 6px; background: var(--c); }
.top { display: flex; flex-wrap: wrap; align-items: center; gap: 8px 10px; font-size: 13px; }
.pill {
  display: inline-flex; align-items: center; gap: 6px; padding: 2px 10px; border-radius: 999px;
  background: color-mix(in srgb, var(--c) 24%, transparent); font-weight: 600;
}
.pill i { width: 8px; height: 8px; border-radius: 50%; background: var(--c); }
.host { display: inline-flex; align-items: center; gap: 4px; color: var(--primary-text-color); min-width: 0; overflow-wrap: anywhere; }
.host ha-icon { --mdc-icon-size: 16px; color: var(--zx-muted); flex: none; }
.age { color: var(--zx-muted); margin-left: auto; white-space: nowrap; font-variant-numeric: tabular-nums; }
.name { font-weight: 600; font-size: 15px; margin-top: 6px; overflow-wrap: anywhere; }
.sub { color: var(--zx-muted); font-size: 13px; margin-top: 4px; display: flex; flex-wrap: wrap; gap: 4px 12px; overflow-wrap: anywhere; }
.ack { display: inline-flex; align-items: center; gap: 4px; color: var(--zx-ok); }
.ack ha-icon { --mdc-icon-size: 15px; }
.actions { display: flex; align-items: center; gap: 4px; }
.icon-btn {
  display: inline-flex; align-items: center; justify-content: center; cursor: pointer;
  width: 36px; height: 36px; border-radius: 50%; border: none; background: transparent;
  color: var(--zx-muted); text-decoration: none; padding: 0;
}
.icon-btn:hover { background: color-mix(in srgb, var(--primary-text-color) 8%, transparent); color: var(--primary-text-color); }
.confirm { display: flex; align-items: center; gap: 8px; font-size: 13px; flex-wrap: wrap; justify-content: flex-end; max-width: 280px; }
.confirm .btn { padding: 6px 12px; font-size: 13px; }
.confirm .btn.danger { background: var(--error-color, #db4437); border-color: var(--error-color, #db4437); color: #fff; }
.more { padding: 12px 22px; border-top: 1px solid var(--zx-border); font-size: 14px; }
.more a { color: var(--zx-accent); }

.state { padding: 36px 20px; text-align: center; }
.state .badge {
  width: 64px; height: 64px; border-radius: 50%; margin: 0 auto 12px;
  display: grid; place-items: center;
  background: color-mix(in srgb, var(--c, var(--zx-ok)) 18%, transparent); color: var(--c, var(--zx-ok));
}
.state .badge ha-icon { --mdc-icon-size: 34px; }
.state h2 { margin: 0 0 4px; font-size: 20px; font-weight: 600; }
.state p { margin: 0; color: var(--zx-muted); }

/* hosts overview */
.overview { display: grid; grid-template-columns: auto minmax(0, 1fr); gap: 24px; align-items: center; padding: 18px 22px; }
.donut {
  width: 112px; height: 112px; border-radius: 50%; position: relative; flex: none;
  background: conic-gradient(var(--segments));
}
.donut::after { content: ""; position: absolute; inset: 14px; border-radius: 50%; background: var(--zx-card); }
.donut b {
  position: absolute; inset: 0; z-index: 1; display: grid; place-items: center;
  font-size: 28px; font-weight: 650; font-variant-numeric: tabular-nums;
}
.legend { display: grid; grid-template-columns: repeat(auto-fit, minmax(130px, 1fr)); gap: 10px 18px; }
.legend div { display: flex; flex-direction: column; gap: 2px; padding-left: 12px; position: relative; }
.legend div::before { content: ""; position: absolute; left: 0; top: 3px; bottom: 3px; width: 4px; border-radius: 2px; background: var(--c); }
.legend span { color: var(--zx-muted); font-size: 13px; }
.legend strong { font-size: 22px; font-weight: 600; font-variant-numeric: tabular-nums; }

.section-head { display: flex; align-items: center; gap: 10px; margin: 4px 2px -4px; }
.section-head .ib {
  width: 34px; height: 34px; border-radius: 11px; display: grid; place-items: center; flex: none;
  background: color-mix(in srgb, var(--c, var(--zx-accent)) 16%, transparent); color: var(--c, var(--zx-accent));
}
.section-head .ib ha-icon { --mdc-icon-size: 20px; }
.section-head h3 { margin: 0; font-size: 17px; font-weight: 600; }
.section-head small { color: var(--zx-muted); font-size: 13px; }
.section-head .pill { margin-left: auto; font-size: 12px; white-space: nowrap; }

.grid { display: grid; gap: 12px; grid-template-columns: repeat(auto-fill, minmax(230px, 1fr)); }
.hcard {
  position: relative; display: flex; align-items: center; gap: 12px; min-width: 0;
  padding: 12px 14px 12px 20px; overflow: hidden;
}
.hcard[data-host] { cursor: pointer; }
.hcard::before { content: ""; position: absolute; inset: 0 auto 0 0; width: 6px; background: var(--c); }
.hcard.p { background: color-mix(in srgb, var(--c) 9%, var(--zx-card)); }
.hcard.off { opacity: 0.6; }
.hcard .ico {
  width: 40px; height: 40px; border-radius: 13px; display: grid; place-items: center; flex: none;
  background: color-mix(in srgb, var(--c) 16%, transparent); color: var(--c);
}
.hcard .ico ha-icon { --mdc-icon-size: 22px; }
.hcard .meta { min-width: 0; flex: 1; }
.hcard .hn { font-weight: 600; font-size: 14px; line-height: 1.25; overflow-wrap: anywhere; }
.hcard .hs { color: var(--zx-muted); font-size: 12.5px; margin-top: 2px; display: flex; align-items: center; gap: 6px; }
.hcard .hs i { width: 8px; height: 8px; border-radius: 50%; background: var(--c); flex: none; }
.hcard .cnt {
  min-width: 24px; padding: 0 8px; border-radius: 999px; background: var(--c); color: #fff;
  font-size: 12px; font-weight: 700; line-height: 24px; text-align: center;
}

/* batteries */
.batt { list-style: none; margin: 0; padding: 6px 0; }
.batt li { display: grid; grid-template-columns: 34px minmax(0, 1fr) 56px; gap: 4px 12px; align-items: center; padding: 10px 20px; }
.batt li + li { border-top: 1px solid var(--zx-border); }
.batt .ic { color: var(--c); --mdc-icon-size: 24px; }
.batt .bn { font-weight: 600; font-size: 14px; overflow-wrap: anywhere; }
.batt .bv { text-align: right; font-weight: 650; font-variant-numeric: tabular-nums; color: var(--c); }
.batt .track { grid-column: 2 / 4; height: 6px; border-radius: 3px; background: color-mix(in srgb, var(--primary-text-color) 10%, transparent); overflow: hidden; }
.batt .track i { display: block; height: 100%; border-radius: 3px; background: var(--c); }
.batt .note { padding: 10px 20px 8px; color: var(--zx-muted); font-size: 13px; border-top: 1px solid var(--zx-border); }

/* touch devices: comfortable tap targets (at least 44 px) */
@media (pointer: coarse) {
  .icon-btn { width: 44px; height: 44px; }
  .btn { min-height: 44px; }
  .tab, .chip { min-height: 40px; }
  .view { min-height: 44px; }
  .hcard { min-height: 64px; }
  .confirm .btn { min-height: 40px; }
}

@media (max-width: 900px) {
  .kpis { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .kpi.first { grid-column: 1 / -1; }
}

/* phones */
@media (max-width: 560px) {
  .bar { padding: 0 calc(12px + var(--zx-safe-r)) 0 calc(8px + var(--zx-safe-l)); gap: 10px; }
  .bar h1 { font-size: 19px; }
  main {
    padding: 12px calc(12px + var(--zx-safe-r)) calc(16px + var(--zx-safe-b)) calc(12px + var(--zx-safe-l));
    gap: 12px;
  }
  /* sources: one scrollable line instead of several rows */
  .tabs { flex-wrap: nowrap; overflow-x: auto; scrollbar-width: none; margin: 0 -12px; padding: 0 12px; }
  .tabs::-webkit-scrollbar { display: none; }
  .tab { white-space: nowrap; flex: none; }

  .hero { padding: 16px; gap: 14px; }
  .hero .orb { width: 52px; height: 52px; border-radius: 16px; }
  .hero .orb ha-icon { --mdc-icon-size: 28px; }
  .hero .txt { flex-basis: calc(100% - 70px); }
  .hero h2 { font-size: 20px; }
  .hero .links { width: 100%; flex-direction: column; }
  .hero .links .btn { width: 100%; min-height: 44px; }

  /* view bar: full width, icon above the label, badge in the corner */
  .views {
    display: grid; grid-auto-flow: column; grid-auto-columns: minmax(0, 1fr); gap: 2px;
    width: 100%; overflow: visible; border-radius: 18px;
  }
  .view {
    flex-direction: column; justify-content: center; gap: 2px; padding: 8px 2px;
    font-size: 12px; line-height: 1.2; border-radius: 14px; min-width: 0; min-height: 52px;
  }
  .view ha-icon { --mdc-icon-size: 22px; }
  .view .badge-n {
    position: absolute; top: 3px; left: calc(50% + 6px);
    min-width: 18px; padding: 0 5px; font-size: 11px; line-height: 18px;
  }

  .kpis { gap: 12px; }
  .kpi { padding: 12px 12px 12px 18px; }
  .kpi .label { font-size: 12px; }
  .kpi .value { font-size: 28px; margin-top: 4px; }
  .kpi .value.text { font-size: 17px; margin-top: 6px; }

  .filters { gap: 6px; }
  .tab, .chip { padding: 6px 12px; font-size: 14px; }

  .row { padding: 12px 8px 12px 18px; gap: 4px; }
  .row .actions { flex-direction: column; align-items: flex-end; }
  .row:has(.confirm) { grid-template-columns: 1fr; }
  .row:has(.confirm) .actions { align-items: stretch; }
  .age { margin-left: 0; }
  .confirm { max-width: none; width: 100%; justify-content: flex-start; margin-top: 4px; }
  .confirm span { flex: 1 1 100%; }
  .confirm .btn { flex: 1 1 0; }
  .more { padding: 12px 18px; }

  .state { padding: 28px 16px; }

  .overview { grid-template-columns: 1fr; justify-items: center; padding: 16px; gap: 16px; }
  .legend { width: 100%; grid-template-columns: repeat(2, minmax(0, 1fr)); }

  .section-head { flex-wrap: wrap; }
  .section-head h3 { font-size: 16px; }

  .grid { grid-template-columns: 1fr; gap: 10px; }
  .hcard { padding: 10px 12px 10px 18px; }

  .batt li { grid-template-columns: 30px minmax(0, 1fr) 50px; padding: 10px 14px; gap: 4px 10px; }
  .batt .note { padding: 10px 14px 8px; }
}
@media (max-width: 360px) {
  .view { font-size: 11px; }
  .kpi .value { font-size: 24px; }
}
@media (prefers-reduced-motion: no-preference) {
  .btn, .icon-btn, .tab, .chip, .view { transition: background-color 0.15s, filter 0.15s, color 0.15s; }
}
@media (prefers-reduced-motion: no-preference) and (hover: hover) {
  .hcard { transition: transform 0.15s, box-shadow 0.15s; }
  .hcard:hover { transform: translateY(-2px); box-shadow: 0 6px 18px rgba(17, 24, 39, 0.14); }
}
`;

const esc = (value) =>
  String(value ?? "").replace(
    /[&<>"']/g,
    (ch) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[ch],
  );

// Only plain web links may end up in a href.
const safeUrl = (value) => (/^https?:\/\//i.test(value || "") ? value : null);

const icon = (name) => `<ha-icon icon="${name}"></ha-icon>`;

class ZabbixNotifyPanel extends HTMLElement {
  constructor() {
    super();
    this._hass = undefined;
    this._narrow = false;
    this._source = undefined; // entity_id of the selected source
    this._filter = undefined; // severity key
    this._view = "problems"; // problems | hosts | devices | batteries
    this._hfilter = ""; // "", "problem", "ok"
    this._confirm = undefined; // event_id waiting for confirmation
    this._signature = "";
    this._timer = undefined;
    this._popup = undefined; // open host popup
    this.attachShadow({ mode: "open" });
    this.shadowRoot.innerHTML = `
      <style>${CSS}</style>
      <div class="bar">
        <ha-menu-button></ha-menu-button>
        <img src="${LOGO_URL}" alt="">
        <h1></h1>
        <span class="source"></span>
      </div>
      <main></main>`;
    this._menu = this.shadowRoot.querySelector("ha-menu-button");
    this._main = this.shadowRoot.querySelector("main");
    this.shadowRoot.addEventListener("click", (ev) => this._onClick(ev));
    this.shadowRoot.addEventListener("keydown", (ev) => {
      if ((ev.key === "Enter" || ev.key === " ") && ev.target.closest?.("[data-host]")) {
        ev.preventDefault();
        this._onClick(ev);
      }
    });
  }

  set hass(hass) {
    this._hass = hass;
    if (this._menu) this._menu.hass = hass;
    if (this._popup) this._popup.hass = hass;
    this._update();
  }

  set narrow(narrow) {
    this._narrow = narrow;
    if (this._menu) this._menu.narrow = narrow;
    this._update();
  }

  // Provided by Home Assistant for panels, unused here.
  set panel(_panel) {}
  set route(_route) {}

  connectedCallback() {
    this._timer = window.setInterval(() => this._tick(), 20000);
    this._update(true);
  }

  disconnectedCallback() {
    window.clearInterval(this._timer);
    this._timer = undefined;
    this._popup?.close();
  }

  // ------------------------------------------------------------------ data

  get _lang() {
    const code = this._hass?.locale?.language || this._hass?.language || "en";
    return code.toLowerCase().startsWith("de") ? "de" : "en";
  }

  get _t() {
    return TEXTS[this._lang];
  }

  _fmt(text, values) {
    return text.replace(/\{(\w+)\}/g, (_, key) => values[key]);
  }

  /** Every configured Zabbix source, found through its "open problems" sensor. */
  _sources() {
    const hass = this._hass;
    if (!hass) return [];
    const registry = hass.entities || {};
    let ids = Object.keys(registry).filter(
      (id) =>
        registry[id].platform === "zabbix_notify" &&
        registry[id].translation_key === "open_problems" &&
        hass.states[id],
    );
    if (!ids.length) {
      // Fallback if the entity registry is not exposed: recognise the sensor by its attributes.
      ids = Object.keys(hass.states).filter(
        (id) =>
          id.startsWith("sensor.") &&
          hass.states[id].attributes.by_severity &&
          Array.isArray(hass.states[id].attributes.problems),
      );
    }
    return ids.sort().map((id) => {
      const device = hass.devices?.[registry[id]?.device_id];
      const lastId = Object.keys(registry).find(
        (other) =>
          registry[other].platform === "zabbix_notify" &&
          registry[other].translation_key === "last_received" &&
          registry[other].device_id === registry[id]?.device_id,
      );
      return {
        id,
        title:
          device?.name_by_user || device?.name || hass.states[id].attributes.friendly_name || id,
        state: hass.states[id],
        last: lastId ? hass.states[lastId] : undefined,
      };
    });
  }

  _selected(sources) {
    return sources.find((s) => s.id === this._source) || sources[0];
  }

  /** The sensor that carries the Zabbix host list in its `result` attribute. */
  _hostSensor() {
    const states = this._hass?.states || {};
    const id = Object.keys(states).find((key) => {
      if (!key.startsWith("sensor.")) return false;
      const result = states[key].attributes.result;
      return Array.isArray(result) && result.length && result[0] && result[0].hostid !== undefined;
    });
    return id ? states[id] : undefined;
  }

  /** Hosts with their state; problems are matched by host name. */
  _hosts(problems) {
    const sensor = this._hostSensor();
    if (!sensor) return undefined;
    const order = (key) => SEVERITIES.indexOf(key);
    const perHost = new Map();
    for (const p of problems) {
      const entry = perHost.get(p.host) || { n: 0, worst: "not_classified" };
      entry.n += 1;
      if (order(p.severity) > order(entry.worst)) entry.worst = p.severity;
      perHost.set(p.host, entry);
    }
    return sensor.attributes.result.map((h) => {
      const hit = perHost.get(h.name) || perHost.get(h.host);
      let state = "ok";
      if (h.status === "1") state = "disabled";
      else if (hit) state = "problem";
      else if (h.maintenance_status === "1") state = "maint";
      return {
        id: h.hostid,
        name: h.name || h.host,
        device: /^ha-/.test(h.host || ""),
        state,
        n: hit?.n || 0,
        color:
          state === "problem"
            ? SEVERITY_COLORS[SEVERITIES.includes(hit.worst) ? hit.worst : "average"]
            : state === "maint"
              ? COLOR_MAINT
              : state === "disabled"
                ? "var(--zx-muted)"
                : "var(--zx-ok)",
      };
    });
  }

  /** Battery sensors of Home Assistant, lowest first; mobile app devices are skipped. */
  _batteries() {
    const hass = this._hass;
    const registry = hass.entities || {};
    const list = [];
    for (const [id, st] of Object.entries(hass.states)) {
      if (!id.startsWith("sensor.") || st.attributes.device_class !== "battery") continue;
      if (registry[id]?.platform === "mobile_app" || registry[id]?.hidden) continue;
      const value = Number(st.state);
      if (st.state === "" || !Number.isFinite(value)) continue;
      const name = (st.attributes.friendly_name || id)
        .replace(/\s+(battery( level)?|batterie(stand)?|akku)$/i, "")
        .trim();
      list.push({ id, name, value: Math.max(0, Math.min(100, value)) });
    }
    return list.sort((a, b) => a.value - b.value);
  }

  // ------------------------------------------------------------- rendering

  _update(force = false) {
    if (!this._hass || !this.isConnected) return;
    const sources = this._sources();
    const current = this._selected(sources);
    const hostSensor = this._hostSensor();
    const view = !hostSensor && this._view !== "problems" && this._view !== "batteries" ? "problems" : this._view;
    const extra =
      view === "batteries"
        ? this._batteries().map((b) => [b.id, b.value])
        : view === "problems"
          ? ""
          : hostSensor?.last_updated;
    const signature = JSON.stringify([
      this._lang,
      this._narrow,
      this._filter,
      this._hfilter,
      view,
      this._confirm,
      current?.id,
      Boolean(hostSensor),
      hostSensor?.last_updated,
      extra,
      sources.map((s) => [s.id, s.title, s.state.last_updated, s.last?.state]),
    ]);
    if (!force && signature === this._signature) return;
    this._signature = signature;
    this._render(sources, current);
  }

  _render(sources, current) {
    const t = this._t;
    const root = this.shadowRoot;
    const focusKey = root.activeElement?.dataset?.key;

    root.querySelector("h1").textContent = t.title;
    root.querySelector(".source").textContent = sources.length > 1 && current ? current.title : "";
    this._menu.hidden = !this._narrow;

    if (!current) {
      this._main.innerHTML = `<div class="card state" style="--c: var(--zx-muted)">
        <div class="badge">${icon(ICONS.alert)}</div>
        <h2>${esc(t.no_source_title)}</h2><p>${esc(t.no_source_text)}</p></div>`;
      return;
    }

    const state = current.state;
    const attrs = state.attributes;
    const unavailable = state.state === "unavailable" || state.state === "unknown";
    const total = unavailable ? 0 : Number(state.state) || 0;
    const problems = Array.isArray(attrs.problems) ? attrs.problems : [];
    const bySeverity = attrs.by_severity || {};
    const baseUrl = safeUrl(attrs.zabbix_url);
    const problemsUrl = safeUrl(attrs.problems_url);
    const highest = [...SEVERITIES].reverse().find((key) => bySeverity[key] > 0);
    // Without data from Zabbix nothing may look fine: grey instead of green.
    const color = unavailable
      ? "var(--zx-muted)"
      : total && highest
        ? SEVERITY_COLORS[highest]
        : "var(--zx-ok)";

    // Host states depend on the problem list, so they are unknown as well.
    const hosts = unavailable ? undefined : this._hosts(problems);
    const view = !hosts && this._view === "hosts" ? "problems" : !hosts && this._view === "devices" ? "problems" : this._view;

    const tabs =
      sources.length > 1
        ? `<div class="tabs" role="group">${sources
            .map(
              (s) =>
                `<button class="tab" data-key="tab-${esc(s.id)}" data-source="${esc(s.id)}" aria-pressed="${
                  s.id === current.id
                }">${esc(s.title)}</button>`,
            )
            .join("")}</div>`
        : "";

    // hero
    const okHosts = hosts ? hosts.filter((h) => h.state !== "problem").length : 0;
    const heroTitle = unavailable
      ? t.unavailable
      : !total
        ? t.all_good
        : total === 1
          ? t.hero_1
          : this._fmt(t.hero_n, { n: total });
    const heroSub = unavailable
      ? t.unavailable_sub
      : hosts
        ? this._fmt(t.hero_sub, { ok: okHosts, total: hosts.length })
        : total && highest
          ? this._fmt(t.highest, { severity: t.severity[highest] })
          : t.none_text;
    const heroIcon = unavailable ? ICONS.alert : total ? "mdi:alert-decagram" : "mdi:shield-check";
    const hero = `<div class="card hero" style="--c: ${color}">
        <div class="orb">${icon(heroIcon)}</div>
        <div class="txt"><h2>${esc(heroTitle)}</h2><p>${esc(heroSub)}</p></div>
        <div class="links">${
          baseUrl
            ? `<a class="btn primary" href="${esc(baseUrl)}" target="_blank" rel="noopener noreferrer">${icon(
                ICONS.open,
              )}${esc(t.open_zabbix)}</a>`
            : ""
        }${
          problemsUrl
            ? `<a class="btn" href="${esc(problemsUrl)}" target="_blank" rel="noopener noreferrer">${icon(
                ICONS.alert,
              )}${esc(t.open_problems_zabbix)}</a>`
            : ""
        }</div>
      </div>`;

    // view switcher (hosts and devices need the host sensor, batteries need no Zabbix data)
    const views = [["problems", t.view_problems, total ? total : 0]];
    if (hosts) {
      views.push(["hosts", t.view_hosts, 0], ["devices", t.view_devices, 0]);
    }
    views.push(["batteries", t.view_batteries, 0]);
    const switcher = `<nav class="views" role="group">${views
      .map(
        ([key, label, n]) =>
          `<button class="view" data-key="view-${key}" data-view="${key}" aria-pressed="${view === key}">${icon(
            ICONS.views[key],
          )}${esc(label)}${n ? `<span class="badge-n" style="--c: ${color}">${n}</span>` : ""}</button>`,
      )
      .join("")}</nav>`;

    let body;
    if (view === "hosts") body = this._renderHosts(hosts);
    else if (view === "devices") body = this._renderDevices(hosts);
    else if (view === "batteries") body = this._renderBatteries();
    else body = this._renderProblems(current, { unavailable, total, problems, bySeverity, highest, color, problemsUrl });

    this._main.innerHTML = `${tabs}${hero}${switcher}${body}`;

    if (focusKey) this.shadowRoot.querySelector(`[data-key="${CSS_ESCAPE(focusKey)}"]`)?.focus();
  }

  _renderProblems(current, { unavailable, total, problems, bySeverity, highest, color, problemsUrl }) {
    const t = this._t;
    const hostNames = Array.isArray(current.state.attributes.affected_hosts)
      ? current.state.attributes.affected_hosts
      : [];
    const visible = this._filter ? problems.filter((p) => p.severity === this._filter) : problems;
    const hidden = Math.max(0, total - problems.length);

    const chips = total
      ? `<div class="filters" role="group">
          <button class="chip" data-key="chip-all" data-filter="" aria-pressed="${!this._filter}">
            ${esc(t.all)} <span class="n">${total}</span></button>
          ${SEVERITIES.filter((key) => bySeverity[key] > 0)
            .reverse()
            .map(
              (key) => `<button class="chip" data-key="chip-${key}" data-filter="${key}"
                aria-pressed="${this._filter === key}" style="--c: ${SEVERITY_COLORS[key]}">
                <span class="dot"></span>${esc(t.severity[key])}
                <span class="n">${bySeverity[key]}</span></button>`,
            )
            .join("")}
        </div>`
      : "";

    const last = current.last;
    const lastText =
      last?.state && !["unknown", "unavailable"].includes(last.state)
        ? `<span data-ago="${esc(last.state)}">${esc(this._ago(last.state))}</span>`
        : esc(t.never);

    let list;
    if (unavailable) {
      list = `<div class="card state" style="--c: var(--zx-muted)"><div class="badge">${icon(
        ICONS.alert,
      )}</div><h2>${esc(t.unavailable)}</h2></div>`;
    } else if (!total) {
      list = `<div class="card state"><div class="badge">${icon(ICONS.check)}</div>
        <h2>${esc(t.none_title)}</h2><p>${esc(t.none_text)}</p></div>`;
    } else {
      list = `<ul class="card list">${visible.map((p) => this._row(p)).join("")}${
        !this._filter && hidden
          ? `<li class="more">${esc(this._fmt(t.more, { n: hidden }))}${
              problemsUrl
                ? ` <a href="${esc(problemsUrl)}" target="_blank" rel="noopener noreferrer">→</a>`
                : ""
            }</li>`
          : ""
      }</ul>`;
    }

    const note = unavailable
      ? t.unknown
      : total && highest
        ? this._fmt(t.highest, { severity: t.severity[highest] })
        : t.all_good;

    return `<section class="kpis">
        <div class="card kpi first" style="--c: ${color}">
          <div class="label">${icon(ICONS.alert)}${esc(t.open_problems)}</div>
          <div class="value">${unavailable ? "–" : total}</div>
          <div class="note">${esc(note)}</div>
        </div>
        <div class="card kpi" style="--c: ${unavailable || hostNames.length ? color : "var(--zx-ok)"}">
          <div class="label">${icon(ICONS.server)}${esc(t.hosts)}</div>
          <div class="value">${unavailable ? "–" : hostNames.length}</div>
          <div class="note">${esc(
            unavailable ? t.unknown : hostNames.slice(0, 4).join(", "),
          )}${hostNames.length > 4 ? " …" : ""}</div>
        </div>
        <div class="card kpi" style="--c: var(--zx-muted)">
          <div class="label">${icon(ICONS.clock)}${esc(t.last_event)}</div>
          <div class="value text">${lastText}</div>
        </div>
      </section>
      ${chips}
      ${list}`;
  }

  _stateLabel(host) {
    const t = this._t;
    if (host.state === "problem") {
      return host.n === 1 ? t.n_problem : this._fmt(t.n_problems, { n: host.n });
    }
    return t[`state_${host.state}`];
  }

  _hostCard(host, fallbackIcon) {
    const label = this._stateLabel(host);
    return `<div class="card hcard${host.state === "problem" ? " p" : ""}${
      host.state === "disabled" ? " off" : ""
    }" style="--c: ${host.color}" data-host="${esc(host.id)}" data-hostname="${esc(host.name)}"
        role="button" tabindex="0" title="${esc(this._t.open_details)}">
        <div class="ico">${icon(hostIcon(host.name, fallbackIcon))}</div>
        <div class="meta"><div class="hn">${esc(host.name)}</div>
          <div class="hs"><i></i>${esc(label)}</div></div>
        ${host.n ? `<span class="cnt">${host.n}</span>` : ""}
      </div>`;
  }

  _hostFilters(list) {
    const t = this._t;
    const bad = list.filter((h) => h.state === "problem").length;
    const chip = (key, label, n, c) =>
      `<button class="chip" data-key="hf-${key || "all"}" data-hfilter="${key}" aria-pressed="${
        this._hfilter === key
      }"${c ? ` style="--c: ${c}"` : ""}>${c ? '<span class="dot"></span>' : ""}${esc(label)} <span class="n">${n}</span></button>`;
    return `<div class="filters" role="group">${chip("", t.all, list.length)}${chip(
      "problem",
      t.hosts_problem,
      bad,
      SEVERITY_COLORS.high,
    )}${chip("ok", t.hosts_ok, list.length - bad, "var(--zx-ok)")}</div>`;
  }

  _applyHostFilter(list) {
    if (this._hfilter === "problem") return list.filter((h) => h.state === "problem");
    if (this._hfilter === "ok") return list.filter((h) => h.state !== "problem");
    return list;
  }

  _sortHosts(list) {
    return [...list].sort(
      (a, b) => (b.state === "problem") - (a.state === "problem") || a.name.localeCompare(b.name, this._lang),
    );
  }

  _renderHosts(hosts) {
    const t = this._t;
    if (!hosts.length) {
      return `<div class="card state" style="--c: var(--zx-muted)"><div class="badge">${icon(
        ICONS.alert,
      )}</div><h2>${esc(t.no_hosts_title)}</h2><p>${esc(t.no_hosts_text)}</p></div>`;
    }
    const servers = hosts.filter((h) => !h.device);
    const count = (state) => hosts.filter((h) => h.state === state).length;
    const parts = [
      ["ok", t.hosts_ok, "var(--zx-ok)"],
      ["problem", t.hosts_problem, SEVERITY_COLORS.high],
      ["maint", t.hosts_maint, COLOR_MAINT],
      ["disabled", t.hosts_disabled, "var(--zx-muted)"],
    ];
    let acc = 0;
    const segments = parts
      .filter(([key]) => count(key))
      .map(([key, , c]) => {
        const from = (acc / hosts.length) * 100;
        acc += count(key);
        return `${c} ${from}% ${(acc / hosts.length) * 100}%`;
      })
      .join(", ");
    const overview = `<div class="card overview">
        <div class="donut" style="--segments: ${segments}"><b>${hosts.length}</b></div>
        <div class="legend">${parts
          .map(([key, label, c]) => `<div style="--c: ${c}"><span>${esc(label)}</span><strong>${count(key)}</strong></div>`)
          .join("")}</div>
      </div>`;
    const shown = this._sortHosts(this._applyHostFilter(servers));
    return `${overview}
      <div class="section-head"><div class="ib">${icon("mdi:server-network")}</div>
        <h3>${esc(t.servers)}</h3></div>
      ${this._hostFilters(servers)}
      ${
        shown.length
          ? `<div class="grid">${shown.map((h) => this._hostCard(h, "mdi:server")).join("")}</div>`
          : `<div class="card state"><p>${esc(t.no_match)}</p></div>`
      }`;
  }

  _renderDevices(hosts) {
    const t = this._t;
    const devices = hosts.filter((h) => h.device);
    if (!devices.length) {
      return `<div class="card state" style="--c: var(--zx-muted)"><div class="badge">${icon(
        ICONS.alert,
      )}</div><h2>${esc(t.no_hosts_title)}</h2><p>${esc(t.no_hosts_text)}</p></div>`;
    }
    const groups = new Map();
    for (const host of devices) {
      const key = hostCategory(host.name);
      groups.set(key, [...(groups.get(key) || []), host]);
    }
    const shownAll = this._applyHostFilter(devices);
    const sections = CATEGORY_ORDER.filter((key) => groups.has(key))
      .map((key) => {
        const list = this._sortHosts(this._applyHostFilter(groups.get(key)));
        if (!list.length) return "";
        const bad = groups.get(key).filter((h) => h.state === "problem").length;
        return `<div class="section-head" style="--c: ${bad ? SEVERITY_COLORS.high : "var(--zx-accent)"}">
            <div class="ib">${icon(CATEGORY_ICONS[key])}</div>
            <h3>${esc(t.cat[key])}</h3><small>${groups.get(key).length}</small>
            ${bad ? `<span class="pill" style="--c: ${SEVERITY_COLORS.high}"><i></i>${esc(bad === 1 ? t.n_problem : this._fmt(t.n_problems, { n: bad }))}</span>` : ""}
          </div>
          <div class="grid">${list.map((h) => this._hostCard(h, CATEGORY_ICONS[key])).join("")}</div>`;
      })
      .join("");
    return `<div class="section-head"><div class="ib">${icon("mdi:home-automation")}</div>
        <div><h3>${esc(t.devices)}</h3><small>${esc(t.devices_note)}</small></div></div>
      ${this._hostFilters(devices)}
      ${shownAll.length ? sections : `<div class="card state"><p>${esc(t.no_match)}</p></div>`}`;
  }

  _renderBatteries() {
    const t = this._t;
    const list = this._batteries();
    if (!list.length) {
      return `<div class="card state" style="--c: var(--zx-muted)"><div class="badge">${icon(
        "mdi:battery-unknown",
      )}</div><h2>${esc(t.batt_none)}</h2></div>`;
    }
    const level = (v) => (v < BATTERY_LOW ? SEVERITY_COLORS.high : v < BATTERY_WARN ? SEVERITY_COLORS.warning : "var(--zx-ok)");
    const iconFor = (v) =>
      v < 10 ? "mdi:battery-alert-variant-outline" : `mdi:battery-${Math.min(100, Math.round(v / 10) * 10)}`;
    return `<div class="section-head"><div class="ib">${icon("mdi:battery-heart-variant")}</div>
        <h3>${esc(t.batt_title)}</h3><small>${list.length}</small></div>
      <div class="card"><ul class="batt">${list
        .map(
          (b) => `<li style="--c: ${level(b.value)}">
          <ha-icon class="ic" icon="${iconFor(b.value)}"></ha-icon>
          <span class="bn">${esc(b.name)}</span><span class="bv">${Math.round(b.value)} %</span>
          <span class="track"><i style="width: ${Math.max(2, b.value)}%"></i></span></li>`,
        )
        .join("")}</ul>
        <div class="note">${esc(this._fmt(t.batt_note, { n: BATTERY_LOW }))}</div></div>`;
  }

  _row(problem) {
    const t = this._t;
    const key = SEVERITIES.includes(problem.severity) ? problem.severity : "not_classified";
    const url = safeUrl(problem.url);
    const confirming = this._confirm === problem.event_id;
    const actions = confirming
      ? `<div class="confirm"><span>${esc(t.dismiss_ask)}</span>
          <button class="btn" data-key="no-${esc(problem.event_id)}" data-cancel>${esc(t.dismiss_no)}</button>
          <button class="btn danger" data-key="yes-${esc(problem.event_id)}" data-dismiss="${esc(
            problem.event_id,
          )}">${esc(t.dismiss_yes)}</button></div>`
      : `${
          url
            ? `<a class="icon-btn" href="${esc(url)}" target="_blank" rel="noopener noreferrer"
                title="${esc(t.open_event)}" aria-label="${esc(t.open_event)}">${icon(ICONS.open)}</a>`
            : ""
        }<button class="icon-btn" data-key="ask-${esc(problem.event_id)}" data-ask="${esc(
          problem.event_id,
        )}" title="${esc(t.dismiss)}" aria-label="${esc(t.dismiss)}">${icon(ICONS.close)}</button>`;
    return `<li class="row" style="--c: ${SEVERITY_COLORS[key]}">
      <div>
        <div class="top">
          <span class="pill"><i></i>${esc(t.severity[key])}</span>
          ${
            problem.host
              ? `<span class="host">${icon(ICONS.server)}${esc(problem.host)}</span>`
              : ""
          }
          ${
            problem.since
              ? `<span class="age" data-since="${esc(problem.since)}">${esc(this._since(problem.since))}</span>`
              : ""
          }
        </div>
        <div class="name">${esc(problem.name || "–")}</div>
        ${
          problem.opdata || problem.acknowledged
            ? `<div class="sub">${problem.opdata ? `<span>${esc(problem.opdata)}</span>` : ""}${
                problem.acknowledged
                  ? `<span class="ack">${icon(ICONS.ack)}${esc(t.acknowledged)}</span>`
                  : ""
              }</div>`
            : ""
        }
      </div>
      <div class="actions">${actions}</div>
    </li>`;
  }

  // ------------------------------------------------------------------ time

  _duration(ms) {
    const t = this._t;
    const minutes = Math.max(0, Math.floor(ms / 60000));
    if (minutes < 1) return null;
    const days = Math.floor(minutes / 1440);
    const hours = Math.floor((minutes % 1440) / 60);
    const mins = minutes % 60;
    if (days) return `${days} ${days === 1 ? t.d : t.ds}${hours ? ` ${hours} ${t.h}` : ""}`;
    if (hours) return `${hours} ${t.h}${mins ? ` ${mins} ${t.min}` : ""}`;
    return `${mins} ${t.min}`;
  }

  _since(iso) {
    const time = this._duration(Date.now() - new Date(iso).getTime());
    return time ? this._fmt(this._t.since, { time }) : this._t.just_now;
  }

  _ago(iso) {
    const time = this._duration(Date.now() - new Date(iso).getTime());
    return time ? this._fmt(this._t.ago, { time }) : this._t.just_now;
  }

  /** Keep the relative times fresh without rebuilding the list. */
  _tick() {
    this.shadowRoot.querySelectorAll("[data-since]").forEach((el) => {
      el.textContent = this._since(el.dataset.since);
    });
    this.shadowRoot.querySelectorAll("[data-ago]").forEach((el) => {
      el.textContent = this._ago(el.dataset.ago);
    });
  }

  // ---------------------------------------------------------------- events

  _onClick(ev) {
    const target = ev.target.closest(
      "[data-source],[data-filter],[data-hfilter],[data-view],[data-ask],[data-cancel],[data-dismiss],[data-host]",
    );
    if (!target) return;
    const data = target.dataset;
    if (data.host !== undefined) {
      this._openHost(data.host, data.hostname);
      return;
    }
    if (data.source !== undefined) {
      this._source = data.source;
      this._filter = undefined;
      this._confirm = undefined;
    } else if (data.view !== undefined) {
      this._view = data.view;
      this._confirm = undefined;
    } else if (data.hfilter !== undefined) {
      this._hfilter = data.hfilter && data.hfilter !== this._hfilter ? data.hfilter : "";
    } else if (data.filter !== undefined) {
      this._filter = data.filter && data.filter !== this._filter ? data.filter : undefined;
    } else if (data.ask !== undefined) {
      this._confirm = data.ask;
    } else if (data.cancel !== undefined) {
      this._confirm = undefined;
    } else if (data.dismiss !== undefined) {
      this._dismiss(data.dismiss);
      return;
    }
    this._update();
  }

  /** Open the popup of a host (loaded on first use). */
  async _openHost(hostid, name) {
    const current = this._selected(this._sources());
    try {
      if (!customElements.get("zabbix-host-popup")) await import(POPUP_URL);
    } catch (err) {
      window.alert(this._t.popup_failed);
      return;
    }
    this._popup?.close();
    const popup = document.createElement("zabbix-host-popup");
    this.shadowRoot.appendChild(popup);
    this._popup = popup;
    popup.open({
      hass: this._hass,
      hostid,
      name,
      entryId: current?.state.attributes.entry_id,
      baseUrl: current?.state.attributes.zabbix_url,
      lang: this._lang,
      onClose: () => {
        if (this._popup === popup) this._popup = undefined;
      },
    });
  }

  async _dismiss(eventId) {
    const current = this._selected(this._sources());
    this._confirm = undefined;
    try {
      await this._hass.callService("zabbix_notify", "dismiss_problem", {
        event_id: eventId,
        entry_id: current?.state.attributes.entry_id,
      });
    } catch (err) {
      window.alert(this._fmt(this._t.dismiss_failed, { error: err?.message || err }));
    }
    this._update(true);
  }
}

// CSS.escape is available in every browser that runs Home Assistant.
const CSS_ESCAPE = (value) => (window.CSS?.escape ? window.CSS.escape(value) : value);

if (!customElements.get("zabbix-notify-panel")) {
  customElements.define("zabbix-notify-panel", ZabbixNotifyPanel);
}
