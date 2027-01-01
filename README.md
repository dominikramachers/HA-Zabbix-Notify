# Zabbix Notify for Home Assistant

[Deutsche Version](README.de.md)

Brings the **problems of your Zabbix server** into Home Assistant: a dashboard in the sidebar and notifications for new, changed and resolved problems. Home Assistant reads the problems itself through the Zabbix API, so nothing has to be configured to send anything in Zabbix.

- One notification **per problem**: the same entry is updated when the problem is acknowledged, changed or resolved
- Works on its own: persistent notifications, optional push to chosen `notify` services, sensors and a bus event for your automations
- Optional bridge to the **Enhanced Notify notification center** (`enhanced_notify`): the three Zabbix types appear there on the first event, and you pick the recipients per type. Nobody gets a push until you select people.
- **Zabbix dashboard** in the sidebar, shipped with the integration and following your Home Assistant theme
- German and English texts

## How it works

```
Zabbix API ◄── read every 30 s ── Zabbix Notify ──► enhanced_notify (if installed)
                                        │        └─► persistent notification / notify services
                                        └──► sensors, dashboard, zabbix_notify_event
```

| In Zabbix | Notification type | Behaviour |
|---|---|---|
| Problem appears | `zabbix_problem` | new entry, title `High: srv01` |
| Problem updated (acknowledged, commented, severity changed, ...) | `zabbix_update` | same entry updated, marked unread again |
| Problem resolved | `zabbix_resolved` | same entry updated; without the notification center the persistent notification is dismissed |

Left out, as in the Zabbix frontend: suppressed problems (maintenance), symptom problems, disabled triggers and hosts, and triggers that depend on another active trigger. A problem that comes and goes between two reads is not reported. The problems that are already open at the first read (or after changing the filter) are shown but not announced.

If Home Assistant or the connection is down, nothing is lost: what appeared or was resolved in the meantime is reported at the next successful read.

## Requirements

- Home Assistant 2025.1 or newer
- A Zabbix server (6.4 or newer) whose API Home Assistant can reach
- A Zabbix API token

## Installation

**HACS:** HACS → ⋮ → *Custom repositories* → add `https://github.com/dominikramachers/HA-Zabbix-Notify` as category *Integration* → install → restart Home Assistant.

**Manual:** copy `custom_components/zabbix_notify` into your `config/custom_components` folder and restart.

## Setup

### 1. Zabbix

1. *Users → Users*: create a user, e.g. `ha-notify`, whose user group has **Read** permission on the host groups you want to see, and whose role allows API access.
2. *Users → API tokens*: create a token for that user.

No media type, macro or action is needed.

### 2. Home Assistant

*Settings → Devices & services → Add integration → Zabbix Notify*: enter a name, the address of Zabbix (e.g. `https://zabbix.example.com`) and the token. Change them later with ⋮ → *Reconfigure*.

### 3. Choose who gets notified

**With the Enhanced Notify notification center:** after the first event the types *Zabbix: Problem*, *Zabbix: Problem updated* and *Zabbix: Problem resolved* appear there. Select the people and the push mode per type. The default is nobody.

**Without it:** open *Configure* on the integration and pick `notify` services per event kind. Empty means no push. Problems of severity High and above are sent as time-sensitive.

## Upgrading from the webhook version

1. Before updating, check that *Zabbix API token* is set in the options of the integration. Without it Home Assistant asks for address and token after the update.
2. Update in HACS and restart Home Assistant.
3. In Zabbix, disable the **action** and the **media type** *Home Assistant (Zabbix Notify)* and remove the macros `{$HA_NOTIFY_URL}`, `{$HA_NOTIFY_TOKEN}` and `{$HA_NOTIFY_PROXY}`. Keep the user and its API token.

## Options

| Option | Meaning |
|---|---|
| Polling interval | 10 to 600 seconds, default 30 |
| Report from severity | problems below it are ignored completely |
| Only these host groups | empty = everything the token may read; subgroups are included |
| Text language | automatic (Home Assistant language), German or English |
| Use the Enhanced Notify notification center | bridge on/off |
| Show Home Assistant notifications | persistent notifications when no notification center is used |
| Link to Zabbix | adds a link to the problem in the Zabbix frontend |
| Address of the Zabbix frontend for links | only if your browser uses another address than Home Assistant |
| Icon of the notifications | icon name (`mdi:server`) or image (`/local/zabbix.png`) of the three Zabbix types in the notification center |
| Show dashboard in the sidebar / for administrators only | the *Zabbix* sidebar entry |
| Push services per kind | used without the notification center |

## Dashboard

Views *Problems*, *Hosts*, *Smart home* (hosts whose technical name starts with `ha-`) and *Batteries* (battery sensors of Home Assistant). A click on a host opens a popup with its values and charts. The ✕ button (service `zabbix_notify.dismiss_problem`) hides a problem in Home Assistant until Zabbix resolves it; Zabbix is not changed.

## Entities and events

- `sensor.<name>_open_problems`: number of open problems, attributes `by_severity`, `affected_hosts`, `zabbix_url`, `problems_url` and `problems` (up to 50). Unavailable while Zabbix cannot be reached.
- `sensor.<name>_last_event`: when the last problem, change or recovery was announced (diagnostic)
- `sensor.<name>_hosts`: number of hosts, the list in the attribute `result`
- Event `zabbix_notify_event` with `kind` (`problem`, `update`, `resolved`), `event_id`, `host`, `name`, `severity` (0-5), `severity_name`, `opdata`, `update_action`, `update_message`, `tags`, `url`

```yaml
triggers:
  - trigger: event
    event_type: zabbix_notify_event
    event_data:
      kind: problem
      severity_name: disaster
actions:
  - action: light.turn_on
    target: { entity_id: light.hallway }
    data: { color_name: red }
```

## Troubleshooting

| Symptom | Cause |
|---|---|
| Home Assistant asks to sign in again | token refused, expired or disabled |
| Sensor *Open problems* unavailable | Zabbix API not reachable, see the log |
| A problem is missing | user of the token lacks Read permission, severity or host group filter, maintenance, dependency |
| Problems appear but no push | no recipients selected in the notification center or no `notify` service chosen |

## Development

```bash
python -m venv venv
venv/bin/pip install pytest-homeassistant-custom-component home-assistant-frontend pyyaml
venv/bin/pytest
```

## License

MIT, see [LICENSE](LICENSE). The Zabbix name and logo are trademarks of Zabbix SIA; this project is not affiliated with or endorsed by Zabbix SIA.
