# Zabbix Notify für Home Assistant

[English version](README.md)

Holt die **Probleme deines Zabbix-Servers** nach Home Assistant: ein Dashboard in der Seitenleiste und Benachrichtigungen bei neuen, geänderten und behobenen Problemen. Home Assistant liest die Probleme selbst über die Zabbix-API, in Zabbix muss nichts zum Senden eingerichtet werden.

- Eine Meldung **pro Problem**: derselbe Eintrag wird aktualisiert, wenn das Problem bestätigt, geändert oder behoben wird
- Funktioniert eigenständig: Home-Assistant-Benachrichtigungen, optionaler Push an gewählte `notify`-Dienste, Sensoren und ein Bus-Event für Automationen
- Optionale Anbindung an die **Benachrichtigungszentrale Enhanced Notify** (`enhanced_notify`): Die drei Zabbix-Typen erscheinen dort beim ersten Ereignis, die Empfänger wählst du pro Typ. Solange niemand ausgewählt ist, bekommt niemand einen Push.
- **Zabbix-Dashboard** in der Seitenleiste, wird mit der Integration mitgeliefert und passt sich dem Home-Assistant-Theme an
- Texte auf Deutsch und Englisch

## Funktionsweise

```
Zabbix-API ◄── alle 30 s lesen ── Zabbix Notify ──► enhanced_notify (falls installiert)
                                        │        └─► HA-Benachrichtigung / notify-Dienste
                                        └──► Sensoren, Dashboard, zabbix_notify_event
```

| In Zabbix | Meldungstyp | Verhalten |
|---|---|---|
| Problem entsteht | `zabbix_problem` | neuer Eintrag, Titel z. B. `Hoch: srv01` |
| Problem geändert (bestätigt, kommentiert, Schweregrad geändert, ...) | `zabbix_update` | derselbe Eintrag wird aktualisiert und wieder ungelesen |
| Problem behoben | `zabbix_resolved` | derselbe Eintrag wird aktualisiert; ohne Benachrichtigungszentrale wird die HA-Benachrichtigung entfernt |

Ausgelassen wird wie im Zabbix-Frontend: unterdrückte Probleme (Wartung), Symptom-Probleme, deaktivierte Trigger und Hosts sowie Trigger, die von einem anderen aktiven Trigger abhängen. Ein Problem, das zwischen zwei Abfragen kommt und geht, wird nicht gemeldet. Was beim ersten Lesen (oder nach einer Filteränderung) schon offen ist, wird angezeigt, aber nicht gemeldet.

Sind Home Assistant oder die Verbindung weg, geht nichts verloren: Was inzwischen entstanden oder behoben ist, wird bei der nächsten erfolgreichen Abfrage gemeldet.

## Voraussetzungen

- Home Assistant 2025.1 oder neuer
- Ein Zabbix-Server (6.4 oder neuer), dessen API Home Assistant erreicht
- Ein Zabbix-API-Token

## Installation

**HACS:** HACS → ⋮ → *Benutzerdefinierte Repositories* → `https://github.com/dominikramachers/HA-Zabbix-Notify` als Kategorie *Integration* hinzufügen → installieren → Home Assistant neu starten.

**Manuell:** `custom_components/zabbix_notify` nach `config/custom_components` kopieren und neu starten.

## Einrichtung

### 1. Zabbix

1. *Users → Users*: Benutzer anlegen, z. B. `ha-notify`, dessen Benutzergruppe **Lesezugriff** auf die gewünschten Hostgruppen hat und dessen Rolle den API-Zugriff erlaubt.
2. *Users → API tokens*: Token für diesen Benutzer erzeugen.

Media Type, Makros oder Action sind nicht nötig.

### 2. Home Assistant

*Einstellungen → Geräte & Dienste → Integration hinzufügen → Zabbix Notify*: Name, Adresse von Zabbix (z. B. `https://zabbix.example.com`) und Token eintragen. Später ändern über ⋮ → *Neu konfigurieren*.

### 3. Empfänger festlegen

**Mit der Benachrichtigungszentrale Enhanced Notify:** Nach dem ersten Ereignis erscheinen dort *Zabbix: Problem*, *Zabbix: Problem aktualisiert* und *Zabbix: Problem behoben*. Pro Typ Personen und Push-Modus wählen. Standard ist niemand.

**Ohne sie:** In der Integration *Konfigurieren* öffnen und pro Ereignisart `notify`-Dienste wählen. Leer bedeutet kein Push. Probleme ab Schweregrad Hoch werden als zeitkritisch gesendet.

## Umstieg von der Webhook-Version

1. Vor dem Update prüfen, dass in den Optionen der Integration das *Zabbix-API-Token* eingetragen ist. Sonst fragt Home Assistant nach dem Update nach Adresse und Token.
2. In HACS aktualisieren und Home Assistant neu starten.
3. In Zabbix die **Action** und den **Media Type** *Home Assistant (Zabbix Notify)* deaktivieren und die Makros `{$HA_NOTIFY_URL}`, `{$HA_NOTIFY_TOKEN}` und `{$HA_NOTIFY_PROXY}` entfernen. Benutzer und API-Token behalten.

## Optionen

| Option | Bedeutung |
|---|---|
| Abfrageintervall | 10 bis 600 Sekunden, Standard 30 |
| Melden ab Schweregrad | Probleme darunter werden komplett ignoriert |
| Nur diese Hostgruppen | leer = alles, was das Token lesen darf; Untergruppen zählen mit |
| Sprache der Texte | automatisch (Sprache von Home Assistant), Deutsch oder Englisch |
| Benachrichtigungszentrale Enhanced Notify nutzen | Anbindung an/aus |
| Home-Assistant-Benachrichtigungen anzeigen | wenn keine Benachrichtigungszentrale genutzt wird |
| Link zu Zabbix | fügt einen Link zum Problem im Zabbix-Frontend hinzu |
| Adresse der Zabbix-Oberfläche für Links | nur wenn dein Browser eine andere Adresse nutzt als Home Assistant |
| Icon der Meldungen | Icon-Name (`mdi:server`) oder Bild (`/local/zabbix.png`) der drei Zabbix-Typen in der Zentrale |
| Dashboard in der Seitenleiste / nur für Administratoren | Eintrag *Zabbix* in der Seitenleiste |
| Push-Dienste je Ereignisart | wird ohne Benachrichtigungszentrale verwendet |

## Dashboard

Ansichten *Probleme*, *Hosts*, *Smarthome* (Hosts, deren technischer Name mit `ha-` beginnt) und *Batterien* (Batteriesensoren aus Home Assistant). Ein Klick auf einen Host öffnet ein Popup mit Werten und Diagrammen. Das ✕ (Dienst `zabbix_notify.dismiss_problem`) blendet ein Problem in Home Assistant aus, bis Zabbix es behoben meldet; in Zabbix ändert sich nichts.

## Entitäten und Ereignisse

- `sensor.<name>_offene_probleme`: Anzahl offener Probleme, Attribute `by_severity`, `affected_hosts`, `zabbix_url`, `problems_url` und `problems` (bis 50). Nicht verfügbar, solange Zabbix nicht erreichbar ist.
- `sensor.<name>_letztes_ereignis`: wann zuletzt ein Problem, eine Änderung oder eine Behebung gemeldet wurde (Diagnose)
- `sensor.<name>_hosts`: Anzahl Hosts, die Liste im Attribut `result`
- Ereignis `zabbix_notify_event` mit `kind` (`problem`, `update`, `resolved`), `event_id`, `host`, `name`, `severity` (0-5), `severity_name`, `opdata`, `update_action`, `update_message`, `tags`, `url`

## Fehlersuche

| Symptom | Ursache |
|---|---|
| Home Assistant will neu angemeldet werden | Token abgelehnt, abgelaufen oder deaktiviert |
| Sensor *Offene Probleme* nicht verfügbar | Zabbix-API nicht erreichbar, siehe Protokoll |
| Ein Problem fehlt | Benutzer des Tokens ohne Leserecht, Filter nach Schweregrad oder Hostgruppe, Wartung, Abhängigkeit |
| Probleme erscheinen, aber kein Push | keine Empfänger in der Zentrale gewählt bzw. kein `notify`-Dienst |

## Entwicklung

```bash
python -m venv venv
venv/bin/pip install pytest-homeassistant-custom-component home-assistant-frontend pyyaml
venv/bin/pytest
```

## Lizenz

MIT, siehe [LICENSE](LICENSE). Name und Logo von Zabbix sind Marken der Zabbix SIA; das Projekt ist weder mit ihr verbunden noch von ihr unterstützt.
