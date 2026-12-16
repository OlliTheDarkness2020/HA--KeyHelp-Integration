<a id="de"></a>
# KeyHelp Integration für Home Assistant

**Deutsch** | [English](#en)

Die Integration verbindet Home Assistant mit einem [KeyHelp](https://www.keyhelp.de)-Server und stellt Server-, Kunden- und Betriebsdaten als Entitäten bereit. Die Kommunikation erfolgt lokal über die KeyHelp REST-API v2.15 – ohne Cloud und ohne zusätzliche Python-Abhängigkeiten.

> **Wichtiger Haftungsausschluss**
>
> Trotz gewissenhafter Programmierung und sorgfältiger Prüfung wird bei Problemen, Datenverlust, etc. keinerlei Haftung übernommen !<br>
> Die Nutzung erfolgt auf eigene Gefahr

> [!NOTE]
> Dies ist ein Community-Projekt und kein offizieller Bestandteil von KeyHelp oder Home Assistant.

| Eigenschaft | Wert |
| --- | --- |
| Integrationstyp | Hub |
| Datenabruf | lokal (Local Polling) |
| API | KeyHelp REST API v2.15 |
| Mindestversion | Home Assistant 2024.11 |
| Geprüft mit | Home Assistant 2026.2.3 |
| Mehrere Server | ja, ein Konfigurationseintrag pro Server |

<a id="de-inhalt"></a>
## Inhalt

1. [Überblick](#de-ueberblick)
2. [Funktionen](#de-funktionen)
3. [Voraussetzungen](#de-voraussetzungen)
4. [Installation](#de-installation)
   - [Marketplace](#de-marketplace)
   - [HACS (Legacy)](#de-hacs)
   - [Manuell](#de-manuell)
5. [Einrichtung](#de-einrichtung)
6. [Optionen](#de-optionen)
7. [Kundenüberwachung](#de-kunden)
8. [Entitäten](#de-entitaeten)
9. [Dienste](#de-dienste)
10. [Fehlerbehebung](#de-fehlerbehebung)
11. [Sicherheit](#de-sicherheit)

<a id="de-ueberblick"></a>
## Überblick

KeyHelp verwaltet Hosting-Server, Kundenkonten, Domains, E-Mail, Datenbanken und weitere Ressourcen. Diese Integration liest die wichtigsten Kennzahlen über die API und aktualisiert sie in festen Intervallen. Schreibende Aktionen sind auf wenige, ausdrücklich aufgerufene Dienste beschränkt.

Die Integration legt ein Gerät für den Server an. Die Kundenüberwachung ist optional: Erst nach dem ausdrücklichen Aktivieren entsteht für jedes Kundenkonto ein eigenes Untergerät mit den jeweiligen Auslastungswerten.

<a id="de-funktionen"></a>
## Funktionen

### Server

- Laufzeit, Last (1/5/15 Minuten und Prozent), Prozesse und E-Mails in der Warteschlange
- Speicherplatz (belegt, frei, Prozent), Arbeitsspeicher, Inodes und Swap (Prozent)
- Zähler für Administratoren, Kunden, Domains, Subdomains, E-Mail-Konten, E-Mail-Adressen, E-Mail-Weiterleitungen, Datenbanken, FTP-Benutzer und Cronjobs
- Belegter Speicher und Traffic des laufenden Monats
- Verfügbare Updates und Sicherheitsupdates
- Versionen von KeyHelp, PHP, Datenbank und Kernel (diagnostisch)

### Kundenkonten

**Die Kundenüberwachung ist optional und standardmäßig deaktiviert.**

- Status (`okay`, `error`, `config_new`, `config_update`) und Sperrstatus
- Auslastung von Speicherplatz, Dateien, Traffic, Domains, Subdomains, E-Mail-Konten, E-Mail-Adressen, E-Mail-Weiterleitungen, Datenbanken, FTP-Benutzern und Cronjobs
- Attribute `max` und `percent` pro Ressource; beim Traffic zusätzlich die Aufteilung nach HTTP, FTP, POP3, IMAP und SMTP

### Betrieb

- Status, Fortschritt und Endzeit der letzten Sicherung
- Fehlgeschlagene Sicherungen der letzten 24 Stunden
- Gesperrte IP-Adressen inklusive Liste als Attribut

### Binärsensoren

- Neustart erforderlich
- Betriebssystem veraltet
- KeyHelp Pro aktiv
- API erreichbar

<a id="de-voraussetzungen"></a>
## Voraussetzungen

| Voraussetzung | Details |
| --- | --- |
| Home Assistant | 2024.11 oder neuer; geprüft mit 2026.2.3 |
| KeyHelp | API v2 aktiviert und ein gültiger API-Schlüssel |
| Netzwerk | Home Assistant erreicht den KeyHelp-Server; HTTPS wird empfohlen |
| Berechtigungen | Der Schlüssel darf die benötigten Lese- und Dienst-Endpunkte verwenden |

Besonders empfohlen:

- API-Zugriff in KeyHelp auf die IP-Adresse von Home Assistant beschränken.
- Einen eigenen API-Schlüssel nur für Home Assistant verwenden.
- HTTPS mit einem gültigen Zertifikat einsetzen.

<a id="de-installation"></a>
## Installation

<a id="de-marketplace"></a>
### Marketplace

Ab Home Assistant 2026.11 löst der **Marketplace** HACS als zentrale Installationsquelle ab.

1. **Einstellungen → Marketplace** öffnen.
2. Oben rechts **Add from link** wählen.
3. Die Repository-URL `https://github.com/OlliTheDarkness2020/HA--KeyHelp-Integration` eintragen; bei Bedarf GitHub verbinden und als Typ **Integration** wählen.
4. Das Repository öffnen, **KeyHelp** installieren und Home Assistant neu starten.

<a id="de-hacs"></a>
### HACS (Legacy)

Für Home Assistant bis 2026.10:

1. HACS öffnen und **Integrationen** auswählen.
2. Über das Menü **Benutzerdefinierte Repositories** öffnen.
3. Die Repository-URL eintragen und die Kategorie **Integration** wählen.
4. **KeyHelp** installieren und Home Assistant neu starten.

<a id="de-manuell"></a>
### Manuell

1. Den Ordner `custom_components/keyhelp` nach `/config/custom_components/keyhelp` kopieren.
2. Home Assistant neu starten.

> [!TIP]
> Nach jeder Installationsvariante muss Home Assistant neu gestartet werden, damit die Integration geladen wird.

<a id="de-einrichtung"></a>
## Einrichtung

1. In KeyHelp die API aktivieren: **Adminbereich → Konfiguration → API**. Einen API-Schlüssel anlegen und optional die IP-Adresse von Home Assistant freigeben.
2. In Home Assistant **Einstellungen → Geräte & Dienste → Integration hinzufügen → KeyHelp** öffnen.
3. Die Verbindungsdaten eingeben und speichern.

| Feld | Bedeutung |
| --- | --- |
| Host | Hostname oder URL des KeyHelp-Servers, z. B. `panel.example.com`, `https://panel.example.com:8443` oder `http://192.0.2.10` |
| API-Schlüssel | Der in KeyHelp erzeugte Schlüssel; das Feld ist maskiert |
| SSL-Zertifikat prüfen | Standardmäßig aktiv; nur bei einem vertrauenswürdigen, selbstsignierten Zertifikat deaktivieren |

Der Host darf ohne Schema eingegeben werden. `https://` und der API-Pfad `/api/v2` werden automatisch ergänzt. Zugangsdaten in der Host-URL werden abgelehnt. Ein abweichender Port wird im Host angegeben.

> [!WARNING]
> HTTP überträgt den API-Schlüssel unverschlüsselt. Verwende HTTP nur in einem vertrauenswürdigen, isolierten Netz.

Beim späteren Ändern der Verbindung über **Konfigurieren** bleibt der gespeicherte API-Schlüssel erhalten, wenn das Schlüsselfeld leer bleibt.

<a id="de-optionen"></a>
## Optionen

Die Optionen lassen sich über **Einstellungen → Geräte & Dienste → KeyHelp → Konfigurieren** anpassen. Änderungen werden nach dem Speichern automatisch übernommen.

| Option | Standard | Bereich | Beschreibung |
| --- | ---: | ---: | --- |
| Server-Intervall | 60 s | 30–600 s | Aktualisierung der Serverdaten |
| Kundenüberwachung | **aus** | – | Kundenkonten und deren Auslastung erfassen |
| Kunden-Intervall | 300 s | 60–3600 s | Aktualisierung der Kundendaten |
| Traffic-Intervall | 900 s | 60–86400 s | Aktualisierung der Traffic-Aufteilung pro Kunde |
| Sicherungen | an | – | Status und Fehler der letzten Sicherungen erfassen |
| Fail2Ban | an | – | Gesperrte IP-Adressen erfassen |

Die Kundenüberwachung ist die einzige Option, die standardmäßig deaktiviert ist. Server-, Sicherungs- und Fail2Ban-Entitäten werden unabhängig davon bereitgestellt.

<a id="de-kunden"></a>
## Kundenüberwachung

**Die Kundenüberwachung ist optional und standardmäßig deaktiviert.**

- Ohne Aktivierung werden keine Kundenkonten abgerufen und keine Kundenentitäten angelegt.
- Nach dem Aktivieren ruft die Integration die Kundenkonten beim nächsten Aktualisierungszyklus ab. Pro Konto entsteht ein Untergerät mit Status, Sperrstatus und Auslastung.
- Die Option kann jederzeit wieder deaktiviert werden.
- Entity-IDs vergibt die Integration einmal beim Anlegen einer Entität. Neustart, Reload und Optionswechsel ändern sie nicht; eine Umbenennung durch den Benutzer bleibt erhalten.

### Verlauf beim Deaktivieren

Beim Deaktivieren fragt Home Assistant, ob der Verlauf der Kundenentitäten gelöscht werden soll.

- **Verlauf löschen:** Die alten Messwerte werden entfernt. Das kann nicht rückgängig gemacht werden.
- **Verlauf behalten:** Die Entitäten werden entfernt, die Historie bleibt zunächst erhalten.
- Beim späteren Reaktivieren kann die vorhandene Historie fortgesetzt werden. Wird sie nicht fortgesetzt, vergibt die Integration neue Entity-IDs, damit alte und neue Messwerte nicht vermischt werden.

<a id="de-entitaeten"></a>
## Entitäten

| Bereich | Entitäten | Hinweise |
| --- | --- | --- |
| Server | Laufzeit, Last, Prozesse, Warteschlange, Speicher, Inodes, Swap, Ressourcenzähler, Traffic, Updates, Versionen | Werte teilweise nur verfügbar, wenn die API sie liefert |
| Binärsensoren | Neustart erforderlich, Betriebssystem veraltet, KeyHelp Pro, API erreichbar | Statuswerte werden direkt aus der API abgeleitet |
| Kunden | Status, Sperre und Auslastung pro Ressource | Nur bei aktivierter Kundenüberwachung; ein Untergerät pro Konto; Attribute enthalten Limit und Prozentwert |
| Betrieb | Letzte Sicherung, fehlgeschlagene Sicherungen, gesperrte IPs | Liste der gesperrten IPs als Attribut |

Die genaue Anzahl der Entitäten hängt von den gelieferten API-Daten und den aktivierten Optionen ab. Kundenentitäten erscheinen erst, nachdem die Kundenüberwachung aktiviert und der erste Abruf abgeschlossen ist.

<a id="de-dienste"></a>
## Dienste

| Dienst | Zweck | Felder |
| --- | --- | --- |
| `keyhelp.reboot_server` | Startet den KeyHelp-Server nach vier Sekunden neu | `config_entry` (optional) |
| `keyhelp.unban_ip` | Entfernt eine IP-Adresse aus allen Fail2Ban-Jails | `ip`, `config_entry` (optional) |
| `keyhelp.create_login_url` | Erzeugt eine 60 Minuten gültige Anmelde-URL für ein Kundenkonto | `client` (ID oder Benutzername), `config_entry` (optional) |
| `keyhelp.set_client_suspended` | Sperrt ein Kundenkonto oder hebt die Sperre auf | `client`, `suspended`, `config_entry` (optional) |

`config_entry` ist nur nötig, wenn mehrere KeyHelp-Server eingerichtet sind. Ohne Angabe verwendet die Integration den einzigen geladenen Eintrag.

### Beispiele

IP-Adresse entsperren:

```yaml
service: keyhelp.unban_ip
data:
  ip: "203.0.113.7"
```

Anmelde-URL erzeugen:

```yaml
service: keyhelp.create_login_url
data:
  client: "mustermann"
response_variable: login
```

Die Antwort enthält `login.url`. Anmelde-URLs sind zeitlich begrenzte Trägertokens und sollten nicht gespeichert oder weitergegeben werden.

Kundenkonto sperren:

```yaml
service: keyhelp.set_client_suspended
data:
  client: "mustermann"
  suspended: true
```

> [!WARNING]
> `keyhelp.reboot_server` startet den Server neu und unterbricht laufende Dienste. Der Dienst ist administrativen Benutzern vorbehalten. Prüfe vor dem Aufruf, ob ein Neustart wirklich erforderlich ist.

<a id="de-fehlerbehebung"></a>
## Fehlerbehebung

| Problem | Mögliche Ursache | Lösung |
| --- | --- | --- |
| `invalid_auth` oder HTTP 401 | API-Schlüssel ungültig, abgelaufen oder widerrufen | Schlüssel in KeyHelp prüfen und neu eingeben |
| `ip_not_allowed` oder HTTP 403 | IP-Adresse von Home Assistant ist nicht freigegeben | Freigabe in KeyHelp anpassen |
| `cannot_connect` | Host, Port, Firewall oder Netzwerk falsch | Host und Erreichbarkeit prüfen; API-Pfad wird automatisch ergänzt |
| Zertifikatsfehler | Selbstsigniertes oder unbekanntes Zertifikat | CA installieren oder SSL-Prüfung nur bei vertrauenswürdigem Server deaktivieren |
| HTTP 500 während eines Webserver-Reloads | KeyHelp ist kurzzeitig nicht verfügbar | Einige Minuten warten; die Integration versucht es erneut |
| Keine Kundenentitäten | Kundenüberwachung deaktiviert oder erster Abruf noch nicht abgeschlossen | Option aktivieren und Aktualisierung abwarten |
| Dienst meldet „Multiple KeyHelp config entries“ | Mehrere Server sind eingerichtet | `config_entry` im Dienstaufruf angeben |
| Wert `unbekannt` bei einem Kundenstatus | Die API liefert Statuscode `0` | Kein Fehler der Integration; Status ist serverseitig unbekannt |

Weitere Details stehen in den Home-Assistant-Protokollen unter **Einstellungen → System → Protokolle**.

<a id="de-sicherheit"></a>
## Sicherheit

- Der API-Schlüssel ist ein Geheimnis. Er wird maskiert eingegeben und nicht im Formular vorausgefüllt.
- HTTPS schützt den Schlüssel auf dem Transportweg. HTTP nur in einem vertrauenswürdigen Netz verwenden.
- Den Schlüssel in KeyHelp auf die IP-Adresse von Home Assistant beschränken.
- Home-Assistant-Backups und `.storage` enthalten den Schlüssel im Klartext. Entsprechend schützen.
- Diagnosedaten sind geschwärzt: API-Schlüssel und Passwörter werden entfernt, von Kunden nur ID, Status und Sperrstatus übertragen. Trotzdem nur bewusst weitergeben.
- Anmelde-URLs sind zeitlich begrenzte Trägertokens: nicht persistieren und nicht breit verteilen.
- Der Neustart-Dienst ist destruktiv und sollte nicht ungeprüft automatisiert werden.

Die vollständige Analyse und die verbleibenden Risiken stehen im [Sicherheitsaudit](SECURITY_AUDIT.md).

---

<a id="en"></a>
# KeyHelp Integration for Home Assistant

[Deutsch](#de) | **English**

This integration connects Home Assistant to a [KeyHelp](https://www.keyhelp.de) server and exposes server, client and operations data as entities. Communication is local through the KeyHelp REST API v2.15, with no cloud service and no additional Python dependencies.

> **Important disclaimer**
>
> Despite careful programming and thorough testing, no liability is accepted for problems, data loss, etc.<br>
> Use at your own risk.

> [!NOTE]
> This is a community project and not an official part of KeyHelp or Home Assistant.

| Property | Value |
| --- | --- |
| Integration type | Hub |
| Data retrieval | Local polling |
| API | KeyHelp REST API v2.15 |
| Minimum version | Home Assistant 2024.11 |
| Verified with | Home Assistant 2026.2.3 |
| Multiple servers | Yes, one config entry per server |

<a id="en-toc"></a>
## Table of Contents

1. [Overview](#en-overview)
2. [Features](#en-features)
3. [Requirements](#en-requirements)
4. [Installation](#en-installation)
   - [Marketplace](#en-marketplace)
   - [HACS (legacy)](#en-hacs)
   - [Manual](#en-manual)
5. [Setup](#en-setup)
6. [Options](#en-options)
7. [Client monitoring](#en-clients)
8. [Entities](#en-entities)
9. [Services](#en-services)
10. [Troubleshooting](#en-troubleshooting)
11. [Security](#en-security)

<a id="en-overview"></a>
## Overview

KeyHelp manages hosting servers, client accounts, domains, email, databases and other resources. This integration reads the most important metrics through the API and refreshes them at fixed intervals. Write actions are limited to a few services that must be called explicitly.

The integration creates one device for the server. Client monitoring is optional: each client account gets its own child device only after monitoring is explicitly enabled.

<a id="en-features"></a>
## Features

### Server

- Uptime, load (1/5/15 minutes and percent), processes and queued email
- Disk space (used, free, percent), memory, inodes and swap (percent)
- Counters for administrators, clients, domains, subdomains, email accounts, email addresses, email forwardings, databases, FTP users and cron jobs
- Used disk space and traffic for the current month
- Available updates and security updates
- KeyHelp, PHP, database and kernel versions (diagnostic)

### Client accounts

**Client monitoring is optional and disabled by default.**

- Status (`okay`, `error`, `config_new`, `config_update`) and suspension state
- Utilisation of disk space, files, traffic, domains, subdomains, email accounts, email addresses, email forwardings, databases, FTP users and cron jobs
- `max` and `percent` attributes per resource; traffic also includes the split by HTTP, FTP, POP3, IMAP and SMTP

### Operations

- Status, progress and end time of the most recent backup
- Failed backups within the last 24 hours
- Banned IP addresses, including the list as an attribute

### Binary sensors

- Reboot required
- Operating system end of life
- KeyHelp Pro active
- API reachable

<a id="en-requirements"></a>
## Requirements

| Requirement | Details |
| --- | --- |
| Home Assistant | 2024.11 or newer; verified with 2026.2.3 |
| KeyHelp | API v2 enabled and a valid API key |
| Network | Home Assistant can reach the KeyHelp server; HTTPS is recommended |
| Permissions | The key may use the required read and service endpoints |

Recommended:

- Restrict API access in KeyHelp to the IP address of Home Assistant.
- Use a dedicated API key for Home Assistant only.
- Use HTTPS with a valid certificate.

<a id="en-installation"></a>
## Installation

<a id="en-marketplace"></a>
### Marketplace

From Home Assistant 2026.11, the **Marketplace** replaces HACS as the central installation source.

1. Open **Settings → Marketplace**.
2. Select **Add from link** in the top right corner.
3. Enter the repository URL `https://github.com/OlliTheDarkness2020/HA--KeyHelp-Integration`; connect GitHub if needed and choose **Integration** as the type.
4. Open the repository, install **KeyHelp** and restart Home Assistant.

<a id="en-hacs"></a>
### HACS (legacy)

For Home Assistant up to 2026.10:

1. Open HACS and select **Integrations**.
2. Open **Custom repositories** from the menu.
3. Enter the repository URL and choose the **Integration** category.
4. Install **KeyHelp** and restart Home Assistant.

<a id="en-manual"></a>
### Manual

1. Copy the `custom_components/keyhelp` folder to `/config/custom_components/keyhelp`.
2. Restart Home Assistant.

> [!TIP]
> Home Assistant must be restarted after any installation method so that the integration is loaded.

<a id="en-setup"></a>
## Setup

1. In KeyHelp, enable the API: **Admin area → Configuration → API**. Create an API key and optionally allow the IP address of Home Assistant.
2. In Home Assistant, open **Settings → Devices & services → Add integration → KeyHelp**.
3. Enter the connection details and save.

| Field | Description |
| --- | --- |
| Host | Hostname or URL of the KeyHelp server, e.g. `panel.example.com`, `https://panel.example.com:8443` or `http://192.0.2.10` |
| API key | The key created in KeyHelp; the field is masked |
| Verify SSL certificate | Enabled by default; disable only for a trusted, self-signed certificate |

The host may be entered without a scheme. `https://` and the API path `/api/v2` are added automatically. Credentials in the host URL are rejected. A non-default port is included in the host.

> [!WARNING]
> HTTP sends the API key unencrypted. Use HTTP only on a trusted, isolated network.

When changing the connection later through **Configure**, the stored API key is kept if the key field is left blank.

<a id="en-options"></a>
## Options

Options are available under **Settings → Devices & services → KeyHelp → Configure**. Changes are applied automatically after saving.

| Option | Default | Range | Description |
| --- | ---: | ---: | --- |
| Server interval | 60 s | 30–600 s | Refresh interval for server data |
| Client monitoring | **off** | – | Collect client accounts and their utilisation |
| Client interval | 300 s | 60–3600 s | Refresh interval for client data |
| Traffic interval | 900 s | 60–86400 s | Refresh interval for per-client traffic breakdown |
| Backups | on | – | Collect status and failures of recent backups |
| Fail2Ban | on | – | Collect banned IP addresses |

Client monitoring is the only option that is disabled by default. Server, backup and Fail2Ban entities are provided independently of it.

<a id="en-clients"></a>
## Client monitoring

**Client monitoring is optional and disabled by default.**

- Without activation, no client accounts are fetched and no client entities are created.
- After activation, the integration fetches client accounts on the next refresh. Each account gets a child device with status, suspension state and utilisation.
- The option can be disabled again at any time.
- The integration assigns entity IDs once when an entity is created. Restarts, reloads and options changes do not alter them, and a rename by the user is preserved.

### History when disabling

When client monitoring is disabled, Home Assistant asks whether the history of the client entities should be deleted.

- **Delete history:** Removes the old measurements. This cannot be undone.
- **Keep history:** The entities are removed, but their history is retained for now.
- If client monitoring is enabled again later, the existing history can be continued. If it is not continued, the integration assigns new entity IDs so old and new measurements are not mixed.

<a id="en-entities"></a>
## Entities

| Area | Entities | Notes |
| --- | --- | --- |
| Server | Uptime, load, processes, queue, memory, inodes, swap, resource counters, traffic, updates, versions | Some values are available only when the API provides them |
| Binary sensors | Reboot required, operating system end of life, KeyHelp Pro, API reachable | States are derived directly from API data |
| Clients | Status, suspension and utilisation per resource | Only with client monitoring enabled; one child device per account; attributes include limit and percentage |
| Operations | Latest backup, failed backups, banned IPs | The banned IP list is exposed as an attribute |

The exact number of entities depends on the API data and enabled options. Client entities appear only after client monitoring is enabled and the first refresh has completed.

<a id="en-services"></a>
## Services

| Service | Purpose | Fields |
| --- | --- | --- |
| `keyhelp.reboot_server` | Reboots the KeyHelp server after four seconds | `config_entry` (optional) |
| `keyhelp.unban_ip` | Removes an IP address from all Fail2Ban jails | `ip`, `config_entry` (optional) |
| `keyhelp.create_login_url` | Creates a login URL for a client account, valid for 60 minutes | `client` (ID or username), `config_entry` (optional) |
| `keyhelp.set_client_suspended` | Suspends or unsuspends a client account | `client`, `suspended`, `config_entry` (optional) |

`config_entry` is required only when multiple KeyHelp servers are configured. Without it, the integration uses the only loaded entry.

### Examples

Unban an IP address:

```yaml
service: keyhelp.unban_ip
data:
  ip: "203.0.113.7"
```

Create a login URL:

```yaml
service: keyhelp.create_login_url
data:
  client: "mustermann"
response_variable: login
```

The response contains `login.url`. Login URLs are time-limited bearer tokens and should not be stored or shared.

Suspend a client account:

```yaml
service: keyhelp.set_client_suspended
data:
  client: "mustermann"
  suspended: true
```

> [!WARNING]
> `keyhelp.reboot_server` reboots the server and interrupts running services. The service is restricted to administrative users. Verify that a reboot is really required before calling it.

<a id="en-troubleshooting"></a>
## Troubleshooting

| Problem | Possible cause | Solution |
| --- | --- | --- |
| `invalid_auth` or HTTP 401 | API key invalid, expired or revoked | Check the key in KeyHelp and enter it again |
| `ip_not_allowed` or HTTP 403 | The Home Assistant IP address is not allowed | Adjust the allowlist in KeyHelp |
| `cannot_connect` | Wrong host, port, firewall or network | Check the host and connectivity; the API path is added automatically |
| Certificate error | Self-signed or unknown certificate | Install the CA or disable SSL verification only for a trusted server |
| HTTP 500 during a web server reload | KeyHelp is temporarily unavailable | Wait a few minutes; the integration retries |
| No client entities | Client monitoring disabled or first refresh not finished | Enable the option and wait for the refresh |
| Service reports “Multiple KeyHelp config entries” | Multiple servers are configured | Pass `config_entry` in the service call |
| Client status is `unknown` | The API returns status code `0` | Not an integration error; the status is unknown on the server |

More details are available in the Home Assistant logs under **Settings → System → Logs**.

<a id="en-security"></a>
## Security

- The API key is a secret. It is entered in a masked field and is never prefilled.
- HTTPS protects the key in transit. Use HTTP only on a trusted network.
- Restrict the key in KeyHelp to the IP address of Home Assistant.
- Home Assistant backups and `.storage` contain the key in plain text. Protect them accordingly.
- Diagnostics are redacted: API keys and passwords are removed, and only the ID, status and suspension state of a client are included. Share them deliberately anyway.
- Login URLs are time-limited bearer tokens: do not persist or widely distribute them.
- The reboot service is destructive and should not be automated without review.

The full analysis and remaining risks are documented in the [security audit](SECURITY_AUDIT.md).

---

[Back to top](#de)

---

**Copyright 2026 - OlliTheDarkness2020**

Veröffentlicht durch SkriptFactory

---

> **Wichtiger Haftungsausschluss / Important disclaimer**
>
> Trotz gewissenhafter Programmierung und sorgfältiger Prüfung wird bei Problemen, Datenverlust, etc. keinerlei Haftung übernommen !<br>
> Die Nutzung erfolgt auf eigene Gefahr
>
> Despite careful programming and thorough testing, no liability is accepted for problems, data loss, etc.<br>
> Use at your own risk.
