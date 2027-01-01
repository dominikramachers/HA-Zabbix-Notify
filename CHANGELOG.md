# Changelog

## 0.5.0

**Breaking change: no webhook any more.** Home Assistant now reads the problems from the Zabbix API itself and creates the notifications from them. Zabbix only needs an API token of a user with read access.

- The webhook, its token and the Zabbix media type are removed.
- Existing sources are migrated automatically if the *Zabbix API token* was already set; otherwise Home Assistant asks for address and token. After the update, disable the old action and media type in Zabbix.
- Problems are read every 30 seconds (adjustable). Nothing gets lost while Home Assistant or the network is down: new and resolved problems are reported afterwards.
- The problems open at the first read are shown but not announced.
- What used to be set in the Zabbix action is an option now: minimum severity and host groups. Suppressed problems (maintenance), symptom problems, disabled and dependent triggers are left out, as in the Zabbix frontend.
- While Zabbix cannot be reached the *Open problems* sensor is unavailable. A refused token starts the sign-in dialog. Address and token can be changed with *Reconfigure*.
- The dashboard shows the state as unknown while the sensor is unavailable, instead of "All clear" and zero problems. The *Hosts* and *Smart home* views are hidden during that time.
- The ✕ button and `zabbix_notify.dismiss_problem` now hide a problem until Zabbix resolves it.
- The sensor *Last event received* is now called *Last event*.
- Notifications, the dashboard, entity IDs and the `zabbix_notify_event` bus event stay as they were.

## 0.4.1

- Fix: the *Hosts* and *Smart home* views disappeared when the hand-made REST sensor with the host list was removed. With an API token set, the integration now provides this list itself: a new sensor *Hosts* reads `host.get` once a minute and carries the list in its `result` attribute (kept out of the recorder). The panel needs no change and no extra setup. Without a token the views behave as before and need a sensor with such an attribute.

## 0.4.0

- **Host popups** in the dashboard: a click on a host card opens a popup with the status, groups and tags of the host, its open problems, the most useful current values and charts (1 h, 6 h, 24 h, 7 days, values on hover). While the popup is open and the tab is visible it refreshes every minute.
  - Which values and charts a host gets is chosen automatically from its items (CPU, memory, load, disk, queries, blocked, streams, response time, temperature, humidity, battery, signal, uptime, certificate, version). Hosts without a match show their first numeric items, so a new host needs no setup.
  - Needs the new option *Zabbix API token (read only)*. Create it in Zabbix for a user with read access only. *Address for the Zabbix API* is optional, empty uses the address of the Zabbix frontend. Without a token the dashboard works as before, only the popups stay off.
  - The token stays in Home Assistant. The panel asks the integration over the new websocket command `zabbix_notify/host_detail` (administrators only); answers are cached for 20 seconds.

## 0.3.0

- The Zabbix dashboard has **views** now, switched with a pill bar below the status header: *Problems* (as before), *Hosts*, *Smart home* and *Batteries*.
  - *Hosts* and *Smart home* need a sensor whose `result` attribute is the Zabbix `host.get` list (`hostid`, `host`, `name`, `status`, `maintenance_status`); without it only *Problems* and *Batteries* are shown. Hosts whose technical name starts with `ha-` count as smart-home devices (grouped by category, with a problem count on every host card), all others as servers and network.
  - *Batteries* lists every Home Assistant battery sensor, lowest first, with a bar and colour (red below 15 %, yellow below 30 %). Mobile app devices are skipped.
- New look: status header with the overall state, theme-aware gradients, a donut for the host states, icons per device, hover effect on cards. The problem list works as before.

## 0.2.0

- New **Zabbix dashboard** in the sidebar (admins), shipped with the integration, no setup. Shows open problems by severity, affected hosts, last event, links to the Zabbix frontend and to each problem, a severity filter and one tab per Zabbix source. Colours follow the Home Assistant theme. Can be switched off with *Show dashboard in the sidebar*.
- New option *Zabbix address*: base URL used for the links; empty uses the address Zabbix announces.
- New service `zabbix_notify.dismiss_problem` (and a ✕ button in the dashboard) to remove a problem whose recovery never arrived, for example when the trigger was disabled in Zabbix. Nothing is sent, and a late duplicate is ignored.
- The integration now shows the Zabbix logo instead of a bell.
- The open-problems sensor has more attributes (`affected_hosts`, `zabbix_url`, `problems_url`; per problem `trigger_id`, `acknowledged`, `since`, `url`) and holds up to 50 problems. The large attributes are excluded from the recorder.
- Internal version constant and manifest version are in sync again.

## 0.1.3

- The notification center was renamed from *DORALAB Notify* (`doralab_notify`) to **Enhanced Notify** (`enhanced_notify`). The bridge uses `enhanced_notify.send` and still falls back to `doralab_notify.send`, so nothing breaks while you switch. No settings need to change.

## 0.1.2

- New option *Icon of the notifications*: shows an icon name or an image (for example `/local/zabbix.png`) for the Zabbix types in the DORALAB notification center instead of the category icon. Needs notification center 0.3.0-beta.3 or newer, older versions ignore it.

## 0.1.1

- Fix: the Zabbix media type import now contains message templates for problem, recovery and update. Without them Zabbix refused to send ("No message defined for media type").

## 0.1.0

- First version: webhook endpoint with token, problem / update / resolved events, one notification per problem
- Optional bridge to the DORALAB notification center (types appear on the first event, no push recipients by default)
- Standalone delivery via persistent notifications and chosen `notify` services
- Sensors for open problems and last event received, `zabbix_notify_event` bus event
- Importable Zabbix webhook media type
