<a id="de-audit"></a>
# Sicherheitsaudit – KeyHelp-Integration

**Deutsch** | [English](#en-audit)

Dieses Dokument bewertet die KeyHelp-Integration für Home Assistant aus Sicherheits- und Robustheitssicht. Es beschreibt den aktuellen Stand, die umgesetzten Schutzmaßnahmen, akzeptierte Restrisiken und die durchgeführten Prüfungen. Vertrauliche Zugangsdaten und Produktions-Hostnamen werden nicht wiedergegeben.

> **Wichtiger Haftungsausschluss**
>
> Trotz gewissenhafter Programmierung und sorgfältiger Prüfung wird bei Problemen, Datenverlust, etc. keinerlei Haftung übernommen !<br>
> Die Nutzung erfolgt auf eigene Gefahr

| Feld | Wert |
| --- | --- |
| Datum | 2. Dezember 2026 |
| Prüfgegenstand | KeyHelp Integration, Version 0.34.7, KeyHelp API v2.15 |
| Codebasis | `8727c7d` |
| Live-System | separates Entwicklungssystem mit Home Assistant 2026.11.3; keine Produktionsinbetriebnahme |
| Ergebnis | keine kritischen oder hohen Sicherheitslücken; 68 Tests bestanden |
| Umfang | statische Prüfung, 68 automatisierte Tests und kontrollierte Live-Prüfungen |

<a id="de-audit-toc"></a>
## Inhalt

1. [Ergebnis auf einen Blick](#de-audit-summary)
2. [Prüfumfang und Methodik](#de-audit-scope)
3. [Vertrauensmodell](#de-audit-trust)
4. [Befundübersicht](#de-audit-overview)
5. [Sicherheitsbefunde im Detail](#de-audit-security)
6. [Funktionale Randbefunde](#de-audit-functional)
7. [Durchgeführte Prüfungen](#de-audit-verification)
8. [Empfehlungen](#de-audit-recommendations)
9. [Restrisiko und Bewertung](#de-audit-residual)

<a id="de-audit-summary"></a>
## 1. Ergebnis auf einen Blick

Die Integration weist **keine kritischen oder hohen Sicherheitslücken** auf. Die wichtigsten Angriffsflächen sind ein API-Schlüssel mit weitreichenden Rechten, ein optional abschaltbarer TLS-Schutz und die bewusst administrative Möglichkeit, einen beliebigen Host einzutragen.

- **Umgesetzt:** maskierte Eingabe des API-Schlüssels, keine Weitergabe des Schlüssels bei Redirects, kontrollierte Fehler bei der Verlaufslöschung, vollständige Übersetzungsschlüssel, klare Validierung eines entladenen Eintrags, kurzer Verbindungstest im Config-Flow und Ablehnung ungültiger Header-Zeichen.
- **Akzeptiert beziehungsweise entschärft:** Klartextspeicherung des Schlüssels in `.storage` und Backups, optional deaktivierte TLS-Prüfung, begrenzte Größenkontrolle von API-Antworten, zeitlich begrenzte Anmelde-URLs und die Wirkung des Neustart-Dienstes.
- **Live geprüft:** Deployment des aktuellen Stands auf dem Entwicklungssystem, Dateihash-Abgleich, Laden des Eintrags, Entitäten, Dienste sowie die Opt-in-Logik der Kundenüberwachung.

Für normale Home-Assistant-Benutzer entsteht keine direkte Privilegienerweiterung: Die schreibenden Dienste sind als administrative Dienste registriert. Automationen und systeminterne Aufrufe ohne Benutzerkontext können diese Prüfung jedoch umgehen; dieser Unterschied ist dokumentiert und sollte bei der Vergabe von Automationsrechten berücksichtigt werden.

<a id="de-audit-scope"></a>
## 2. Prüfumfang und Methodik

**Im Umfang:**

- `custom_components/keyhelp/` einschließlich API-Client, Config- und Options-Flow, Koordinatoren, Entity-Aufbau, Registry-Hilfen, Dienste, Diagnose und Übersetzungen
- zugehörige Tests unter `tests/`
- Verhalten bei Fehlern, Zeitüberschreitungen, Redirects und Deinstallation beziehungsweise Deaktivierung

**Nicht im Umfang:**

- Home-Assistant-Core, aiohttp-Implementierung und Betriebssystem des Servers
- Konfiguration und Härtung des KeyHelp-Servers, Webserver, TLS-Terminierung und Firewall
- Penetrationstests gegen den Produktivserver oder aktive Ausnutzung von Befunden

**Methodik:**

- manuelle Codeprüfung der sicherheitsrelevanten Pfade
- automatisierte Tests mit `pytest` und `pytest-homeassistant-custom-component` (68 Tests)
- kontrollierte Live-Prüfungen auf einem separaten, ausdrücklich freigegebenen Entwicklungssystem: Deployment, Neustart, Config-Flow, Options-Flow, Entitäten und Dienste; keine Produktion
- Abgleich des ausgerollten Stands über Dateihashes (17 von 17 Dateien)

<a id="de-audit-trust"></a>
## 3. Vertrauensmodell

Die Integration geht von folgenden Annahmen aus:

- Der KeyHelp-Server und der Home-Assistant-Host sind vertrauenswürdig.
- Der API-Schlüssel gehört zu einem administrativen Konto und wird ausschließlich für diese Integration verwendet.
- Home Assistant und der KeyHelp-Server kommunizieren über ein vertrauenswürdiges Netz; bei HTTPS ist das Zertifikat gültig oder die Prüfung wurde bewusst deaktiviert.
- Benutzer mit Zugriff auf Home-Assistant-Automationen und Dienste werden als vertrauenswürdig behandelt.

<a id="de-audit-overview"></a>
## 4. Befundübersicht

| ID | Thema | Status | Bewertung |
| --- | --- | --- | --- |
| N-1 | API-Schlüssel im Formular | umgesetzt | maskiert, nicht vorausgefüllt |
| N-2 | Speicherung des Schlüssels | akzeptiert | `.storage` und Backups schützen |
| N-3 | HTTP und deaktivierte TLS-Prüfung | akzeptiert | Warnungen vorhanden; nur vertrauenswürdiges Netz |
| N-4 | Anmelde-URLs als Trägertokens | akzeptiert | zeitlich begrenzt, nicht persistieren |
| N-5 | Neustart-Dienst und Automationen | akzeptiert | administrativ; restriktiv behandeln |
| N-6 | `X-API-Key` bei Redirects | umgesetzt | Redirects werden nicht verfolgt |
| N-7 | Größe von API-Antworten | akzeptiert | Server gehört zum Vertrauensmodell |
| N-8 | Fehler bei der Verlaufslöschung | umgesetzt | Rückgabewert und Benachrichtigung |
| I-1 | DELETE-Wiederholung | akzeptiert | irreführender 404 nach erfolgreichem Löschen möglich |
| F-1 | Übersetzungsabdeckung | teilweise | Schlüsselparität; Verlaufsbenachrichtigung fest deutsch |
| F-2 | Entladener Eintrag bei Dienstaufruf | umgesetzt | kontrollierter `service_validation_error` |
| F-3 | Langsamer Verbindungstest | umgesetzt | ein Versuch, 15 Sekunden Zeitlimit |
| F-4 | Ungültige Header-Zeichen im Schlüssel | umgesetzt | `invalid_api_key` vor dem Request |

<a id="de-audit-security"></a>
## 5. Sicherheitsbefunde im Detail

### N-1 – API-Schlüssel im Formular

**Status: umgesetzt.** Der API-Schlüssel wird in einem maskierten Feld eingegeben und nicht vorausgefüllt. Beim späteren Ändern der Verbindung bleibt der gespeicherte Schlüssel erhalten, wenn das Feld leer bleibt. Der Schlüssel erscheint nicht in den Formularwerten der Benutzeroberfläche.

**Wirkung:** Schulterblicke und versehentliche Offenlegung im Formular werden reduziert. **Grenze:** Der Schlüssel liegt weiterhin im Konfigurationseintrag und damit in `.storage`; siehe N-2.

### N-2 – Speicherung des Schlüssels

**Status: akzeptiert.** Home Assistant speichert den API-Schlüssel im Konfigurationseintrag. `.storage` und Home-Assistant-Backups enthalten ihn im Klartext.

**Wirkung:** Wer Zugriff auf diese Dateien oder Backups erlangt, kann den Schlüssel lesen. **Auflage:** `.storage`, Backups und Diagnosedaten wie Zugangsdaten schützen; den Schlüssel bei Verdacht in KeyHelp rotieren.

### N-3 – HTTP und deaktivierte TLS-Prüfung

**Status: akzeptiert, dokumentiert.** Die Integration erlaubt HTTP und das Deaktivieren der Zertifikatsprüfung. In beiden Fällen entstehen Warnungen im Protokoll.

**Wirkung:** Bei HTTP wird der Schlüssel unverschlüsselt übertragen; bei deaktivierter Prüfung ist ein Man-in-the-Middle-Angriff erleichtert. **Auflage:** HTTPS mit gültigem Zertifikat verwenden; Ausnahmen nur in einem vertrauenswürdigen, isolierten Netz.

### N-4 – Anmelde-URLs als Trägertokens

**Status: akzeptiert, dokumentiert.** `keyhelp.create_login_url` erzeugt eine zeitlich begrenzte URL, die ohne zusätzliche Anmeldung Zugriff auf ein Kundenkonto ermöglicht. Die URL wird als Dienstantwort zurückgegeben und nicht protokolliert.

**Wirkung:** Wer die URL erhält, kann sich als Kunde anmelden. **Auflage:** Die URL nicht persistieren, nicht in Benachrichtigungen oder Protokolle schreiben und nur an den vorgesehenen Empfänger weitergeben.

### N-5 – Destruktiver Neustart-Dienst und Automationen

**Status: akzeptiert, dokumentiert.** `keyhelp.reboot_server` ist ein administrativer Dienst und startet den Server nach vier Sekunden neu. Aufrufe aus Automationen oder Systemkontexten haben keinen Benutzerkontext und können die administrative Prüfung umgehen.

**Wirkung:** Eine fehlerhafte Automation kann den Server unerwartet neu starten. **Auflage:** Automationen mit diesem Dienst restriktiv behandeln, Bedingungen und Freigaben ergänzen und den Dienst nicht unbeaufsichtigt exponieren.

### N-6 – `X-API-Key` bei Cross-Origin-Redirects

**Status: umgesetzt.** Der API-Client folgt keinen Redirects und behandelt 3xx-Antworten als Fehler. Bei Cross-Origin-Redirects entfernt aiohttp nur `Authorization`, nicht den benutzerdefinierten Header `X-API-Key`.

**Wirkung:** Ein Redirect zu einem fremden Host kann den Schlüssel nicht über diesen Pfad offenlegen. **Absicherung:** Ein Test stellt sicher, dass das Redirect-Ziel nicht kontaktiert wird.

### N-7 – Unbegrenzte Antwortgröße

**Status: akzeptiert.** Die Antwort wird vollständig als Text gelesen, bevor sie verarbeitet wird. Es gibt keine explizite Obergrenze.

**Wirkung:** Ein kompromittierter oder fehlerhafter Server könnte den Speicher von Home Assistant belasten. **Bewertung:** Der Server gehört zum Vertrauensmodell; das Risiko ist für den vorgesehenen Betrieb akzeptabel.

### N-8 – Fehlgeschlagene Verlaufslöschung

**Status: umgesetzt.** Die Löschfunktion gibt Erfolg oder Fehler als Wahrheitswert zurück. Bei einem Fehler erstellt die Integration eine persistente Benachrichtigung; bei Erfolg wird eine frühere Benachrichtigung entfernt.

**Wirkung:** Ein fehlgeschlagenes Löschen bleibt sichtbar und wird nicht stillschweigend übergangen. **Absicherung:** Tests decken den Fehlerfall und die ausstehenden Purge-IDs ab.

### I-1 – DELETE-Wiederholung

**Status: akzeptiert.** DELETE wird bei bestimmten Serverfehlern wiederholt. War die erste Löschung bereits erfolgreich, kann die Wiederholung 404 zurückgeben, obwohl das Ziel entfernt wurde.

**Wirkung:** Der Benutzer sieht einen Fehler, obwohl die Aktion erfolgreich war. **Bewertung:** niedrig; die Daten sind konsistent, die Rückmeldung kann jedoch irreführen.

<a id="de-audit-functional"></a>
## 6. Funktionale Randbefunde

### F-1 – Übersetzungsabdeckung

**Status: teilweise.** `strings.json`, `translations/de.json` und `translations/en.json` enthalten dieselben Blatt-Schlüssel. Ein Test vergleicht die Schlüssel und verhindert neue Lücken. Die fest deutsch formulierte Verlaufsbenachrichtigung in `history.py` bleibt als bekannte i18n-Lücke bestehen.

### F-2 – Dienst mit einem ausdrücklich genannten, entladenen Eintrag

**Status: umgesetzt.** Für einen ausdrücklich genannten Eintrag prüft `_resolve_entry()` den Zustand `ConfigEntryState.LOADED`. Ist der Eintrag nicht geladen, löst die Auflösung eine `ServiceValidationError` mit der Meldung `KeyHelp config entry is not loaded: <entry_id>` aus. Der Aufrufer erhält damit einen kontrollierten `service_validation_error` statt eines `AttributeError`.

**Absicherung:** Ein Regressionstest deckt diesen Fall ab.

### F-3 – Langsamer Verbindungstest im Config-Flow

**Status: umgesetzt, nicht sicherheitskritisch.** Der Config-Flow erstellt den Validierungsclient mit `FIRST_REFRESH_TIMEOUT` (15 Sekunden) und setzt `retry = False`. Der erste Verbindungstest führt damit genau einen Versuch aus; erst der reguläre Client nach erfolgreicher Einrichtung verwendet das normale 30-Sekunden-Zeitlimit und die Wiederholungslogik.

**Absicherung:** Ein Test stellt sicher, dass genau eine Anfrage gesendet wird, `retry` deaktiviert ist und das 15-Sekunden-Zeitlimit verwendet wird.

### F-4 – API-Schlüssel mit ungültigen Header-Zeichen

**Status: umgesetzt.** `KeyHelpClient` validiert den Schlüssel vor der ersten Anfrage. Nicht-Strings sowie Zeichen mit `ord < 0x20` oder `ord == 0x7F` lösen `KeyHelpInvalidApiKey` aus. Der Config-Flow fängt diese Ausnahme vor dem allgemeinen `ValueError` ab und liefert `{"base": "invalid_api_key"}`.

**Absicherung:** Parametrisierte Tests decken Zeilenumbruch, Wagenrücklauf und Nullbyte ab.

<a id="de-audit-verification"></a>
## 7. Durchgeführte Prüfungen

| Prüfung | Ergebnis |
| --- | --- |
| Testsuite | **68 Tests bestanden** |
| Python-Kompilierung | erfolgreich |
| Abhängigkeiten | `pip check` ohne defekte Anforderungen |
| JSON-Dateien | 5 von 5 gültig |
| Übersetzungsparität | `strings.json`, Deutsch und Englisch haben identische Schlüssel |
| Secret-Scan | keine fest eingebauten Schlüssel oder Passwörter gefunden |
| Home-Assistant-Konfiguration | `ha core check` erfolgreich |
| Deployment-Abgleich | 17 von 17 Dateien hashgleich mit `8727c7d` |
| Config Entry | Version 2, geladen, Standardoptionen ohne Kundenüberwachung |
| Entitäten ohne Opt-in | 41 Server- und Betriebsentitäten, keine Kundenentitäten |
| Entitäten mit Opt-in | 54 Entitäten, davon 13 Kundenentitäten für ein Testkonto |
| Opt-out | 41 Entitäten; Kundenentitäten werden wieder entfernt |
| Dienst | `keyhelp.unban_ip` erfolgreich ausgeführt |
| Testeintrag | nach der Prüfung vollständig entfernt |

> [!IMPORTANT]
> Die Live-Prüfung erfolgte auf einem separaten, ausdrücklich freigegebenen Entwicklungssystem mit Home Assistant 2026.11.3. Der aktuelle Stand wurde dort ausgerollt und per Dateihash geprüft. Da auf dem Entwicklungssystem kein KeyHelp-Konfigurationseintrag mehr vorhanden war, wurde die Opt-in-Logik mit einem temporären Eintrag gegen einen lokalen Mock-Endpunkt geprüft und der Eintrag anschließend entfernt. Damit sind Config-Flow, Options-Flow, Entitäten, Dienste und Deployment live geprüft; die Interoperabilität mit einem echten KeyHelp-Server war nicht Teil dieser Live-Prüfung. Eine Produktionsinbetriebnahme war nicht Teil der Prüfung.

<a id="de-audit-recommendations"></a>
## 8. Empfehlungen

**Vor einem Release oder Deployment:**

1. Die 68 Regressionstests in der CI ausführen und den geprüften Stand unverändert deployen.
2. Vor einem Produktionsrollout Backup und Rückweg anlegen, Dateihashes erneut abgleichen und `ha core check` ausführen.
3. Die produktionsspezifische TLS- und KeyHelp-Konfiguration prüfen, insbesondere Zertifikatsprüfung und IP-Freigabe des API-Schlüssels.
4. Nach dem Deployment Config Entry, Entitäten, Dienste und Logs prüfen; bei Auffälligkeiten den vorherigen Stand zurückspielen.

**Betrieb:**

- API-Schlüssel in KeyHelp auf die IP-Adresse von Home Assistant beschränken.
- HTTPS mit gültigem Zertifikat verwenden; HTTP und deaktivierte TLS-Prüfung nur in einem vertrauenswürdigen Netz.
- `.storage` und Backups wie Zugangsdaten schützen; Schlüssel bei Verdacht rotieren.
- Diagnosedaten nur nach Prüfung weitergeben.
- Automationen mit `keyhelp.reboot_server` restriktiv behandeln und gegen unbeabsichtigte Aufrufe absichern.

<a id="de-audit-residual"></a>
## 9. Restrisiko und Bewertung

Für den vorgesehenen Betrieb in einem vertrauenswürdigen Netz ist das Risiko **akzeptabel, aber nicht frei von Restrisiken**. Es gibt keine kritischen oder hohen Befunde. Die mittleren Risiken betreffen die Speicherung des Schlüssels und den optionalen TLS-Schutz; beide sind architektonisch beziehungsweise betrieblich bedingt und durch klare Betriebsauflagen beherrschbar.

Die funktionalen Kontrollen F-2 bis F-4 sind implementiert und durch Tests abgedeckt. Für einen breiten Produktionseinsatz bleibt der Stand kontrolliert auszurollen, per Dateihash zu prüfen und anschließend anhand von Logs, Eintrag, Entitäten und Diensten zu verifizieren.

---

<a id="en-audit"></a>
# Security Audit – KeyHelp Integration

[Deutsch](#de-audit) | **English**

This document assesses the KeyHelp integration for Home Assistant from a security and robustness perspective. It describes the current state, implemented safeguards, accepted residual risks and the checks performed. Confidential credentials and production hostnames are not reproduced.

> **Important disclaimer**
>
> Despite careful programming and thorough testing, no liability is accepted for problems, data loss, etc.<br>
> Use at your own risk.

| Field | Value |
| --- | --- |
| Date | 2 December 2026 |
| Subject | KeyHelp integration, version 0.34.7, KeyHelp API v2.15 |
| Code base | `8727c7d` |
| Live system | separate development system with Home Assistant 2026.11.3; no production rollout |
| Result | no critical or high security vulnerabilities; 68 tests passed |
| Scope | static review, 68 automated tests and controlled live checks |

<a id="en-audit-toc"></a>
## Table of Contents

1. [Executive summary](#en-audit-summary)
2. [Scope and methodology](#en-audit-scope)
3. [Trust model](#en-audit-trust)
4. [Findings overview](#en-audit-overview)
5. [Detailed security findings](#en-audit-security)
6. [Functional edge cases](#en-audit-functional)
7. [Verification](#en-audit-verification)
8. [Recommendations](#en-audit-recommendations)
9. [Residual risk and assessment](#en-audit-residual)

<a id="en-audit-summary"></a>
## 1. Executive summary

The integration has **no critical or high security vulnerabilities**. The main attack surfaces are an API key with broad permissions, optionally disabled TLS protection, and the deliberately administrative ability to enter an arbitrary host.

- **Implemented:** masked API-key entry, no key forwarding on redirects, controlled history-deletion errors, complete translation keys, clear validation of an unloaded entry, a short connection test in the config flow and rejection of invalid header characters.
- **Accepted or mitigated:** plain-text storage of the key in `.storage` and backups, optionally disabled TLS verification, limited control of API response size, time-limited login URLs and the impact of the reboot service.
- **Live-verified:** deployment of the current state to the development system, file-hash comparison, entry loading, entities, services and the opt-in behaviour of client monitoring.

For normal Home Assistant users there is no direct privilege escalation: the write services are registered as administrative services. Automations and system-internal calls without a user context can bypass this check; the difference is documented and should be considered when granting automation permissions.

<a id="en-audit-scope"></a>
## 2. Scope and methodology

**In scope:**

- `custom_components/keyhelp/`, including the API client, config and options flow, coordinators, entity setup, registry helpers, services, diagnostics and translations
- the associated tests under `tests/`
- behaviour on errors, timeouts, redirects and uninstallation or disabling

**Out of scope:**

- Home Assistant Core, the aiohttp implementation and the server operating system
- configuration and hardening of the KeyHelp server, web server, TLS termination and firewall
- penetration tests against the production server or active exploitation of findings

**Methodology:**

- manual code review of security-relevant paths
- automated tests with `pytest` and `pytest-homeassistant-custom-component` (68 tests)
- controlled live checks on a separate, explicitly authorised development system: deployment, restart, config flow, options flow, entities and services; no production
- comparison of the deployed state by file hash (17 of 17 files)

<a id="en-audit-trust"></a>
## 3. Trust model

The integration assumes the following:

- The KeyHelp server and the Home Assistant host are trusted.
- The API key belongs to an administrative account and is used exclusively for this integration.
- Home Assistant and the KeyHelp server communicate over a trusted network; with HTTPS the certificate is valid or verification was deliberately disabled.
- Users with access to Home Assistant automations and services are treated as trusted.

<a id="en-audit-overview"></a>
## 4. Findings overview

| ID | Topic | Status | Assessment |
| --- | --- | --- | --- |
| N-1 | API key in the form | implemented | masked, not prefilled |
| N-2 | Key storage | accepted | protect `.storage` and backups |
| N-3 | HTTP and disabled TLS verification | accepted | warnings present; trusted network only |
| N-4 | Login URLs as bearer tokens | accepted | time-limited, do not persist |
| N-5 | Reboot service and automations | accepted | administrative; treat restrictively |
| N-6 | `X-API-Key` on redirects | implemented | redirects are not followed |
| N-7 | API response size | accepted | server is part of the trust model |
| N-8 | History deletion errors | implemented | return value and notification |
| I-1 | DELETE retry | accepted | misleading 404 after successful deletion is possible |
| F-1 | Translation coverage | partial | key parity; history notification is hard-coded German |
| F-2 | Unloaded entry on service call | implemented | controlled `service_validation_error` |
| F-3 | Slow connection test | implemented | one attempt, 15-second timeout |
| F-4 | Invalid header characters in the key | implemented | `invalid_api_key` before the request |

<a id="en-audit-security"></a>
## 5. Detailed security findings

### N-1 – API key in the form

**Status: implemented.** The API key is entered in a masked field and is not prefilled. When changing the connection later, the stored key is kept if the field is left blank. The key does not appear in the form values of the user interface.

**Effect:** Reduces shoulder surfing and accidental disclosure in the form. **Limit:** The key still resides in the config entry and therefore in `.storage`; see N-2.

### N-2 – Key storage

**Status: accepted.** Home Assistant stores the API key in the config entry. `.storage` and Home Assistant backups contain it in plain text.

**Effect:** Anyone with access to these files or backups can read the key. **Requirement:** Protect `.storage`, backups and diagnostics like credentials; rotate the key in KeyHelp if compromise is suspected.

### N-3 – HTTP and disabled TLS verification

**Status: accepted, documented.** The integration permits HTTP and disabling certificate verification. Both cases produce warnings in the log.

**Effect:** With HTTP the key is transmitted unencrypted; with verification disabled, a man-in-the-middle attack is easier. **Requirement:** Use HTTPS with a valid certificate; exceptions only on a trusted, isolated network.

### N-4 – Login URLs as bearer tokens

**Status: accepted, documented.** `keyhelp.create_login_url` creates a time-limited URL that grants access to a client account without an additional login. The URL is returned as a service response and is not logged.

**Effect:** Anyone who receives the URL can sign in as the client. **Requirement:** Do not persist the URL, do not write it to notifications or logs, and pass it only to the intended recipient.

### N-5 – Destructive reboot service and automations

**Status: accepted, documented.** `keyhelp.reboot_server` is an administrative service and reboots the server after four seconds. Calls from automations or system contexts have no user context and can bypass the administrative check.

**Effect:** A faulty automation can reboot the server unexpectedly. **Requirement:** Treat automations using this service restrictively, add conditions and approvals, and do not expose the service without supervision.

### N-6 – `X-API-Key` on cross-origin redirects

**Status: implemented.** The API client does not follow redirects and treats 3xx responses as errors. On cross-origin redirects, aiohttp removes only `Authorization`, not the custom `X-API-Key` header.

**Effect:** A redirect to a foreign host cannot expose the key through this path. **Safeguard:** A test ensures that the redirect target is not contacted.

### N-7 – Unbounded response size

**Status: accepted.** The response is read completely as text before processing. There is no explicit upper limit.

**Effect:** A compromised or faulty server could strain Home Assistant memory. **Assessment:** The server is part of the trust model; the risk is acceptable for the intended deployment.

### N-8 – Failed history deletion

**Status: implemented.** The deletion function returns success or failure as a Boolean. On failure, the integration creates a persistent notification; on success, it dismisses an earlier notification.

**Effect:** A failed deletion remains visible and is not silently ignored. **Safeguard:** Tests cover the failure case and pending purge IDs.

### I-1 – DELETE retry

**Status: accepted.** DELETE is retried on certain server errors. If the first deletion already succeeded, the retry may return 404 even though the target is gone.

**Effect:** The user sees an error although the action succeeded. **Assessment:** Low; the data is consistent, but the response can be misleading.

<a id="en-audit-functional"></a>
## 6. Functional edge cases

### F-1 – Translation coverage

**Status: partial.** `strings.json`, `translations/de.json` and `translations/en.json` contain the same leaf keys. A test compares the keys and prevents new gaps. The hard-coded German history notification in `history.py` remains a known i18n gap.

### F-2 – Service with an explicitly named, unloaded entry

**Status: implemented.** For an explicitly named entry, `_resolve_entry()` checks `entry.state is ConfigEntryState.LOADED`. If the entry is not loaded, resolution raises a `ServiceValidationError` with the message `KeyHelp config entry is not loaded: <entry_id>`. The caller therefore receives a controlled `service_validation_error` instead of an `AttributeError`.

**Safeguard:** A regression test covers this case.

### F-3 – Slow connection test in the config flow

**Status: implemented, not security-critical.** The config flow builds the validation client with `FIRST_REFRESH_TIMEOUT` (15 seconds) and sets `retry = False`. The initial connection test therefore performs exactly one attempt; only the regular client after successful setup uses the normal 30-second timeout and retry logic.

**Safeguard:** A test ensures that exactly one request is sent, `retry` is disabled and the 15-second timeout is used.

### F-4 – API key with invalid header characters

**Status: implemented.** `KeyHelpClient` validates the key before the first request. Non-strings and characters with `ord < 0x20` or `ord == 0x7F` raise `KeyHelpInvalidApiKey`. The config flow catches this exception before the generic `ValueError` and returns `{"base": "invalid_api_key"}`.

**Safeguard:** Parameterised tests cover newline, carriage return and null byte.

<a id="en-audit-verification"></a>
## 7. Verification

| Check | Result |
| --- | --- |
| Test suite | **68 tests passed** |
| Python compilation | successful |
| Dependencies | `pip check` without broken requirements |
| JSON files | 5 of 5 valid |
| Translation parity | `strings.json`, German and English have identical keys |
| Secret scan | no hard-coded keys or passwords found |
| Home Assistant configuration | `ha core check` successful |
| Deployment comparison | 17 of 17 files hash-equal to `8727c7d` |
| Config entry | version 2, loaded, default options without client monitoring |
| Entities without opt-in | 41 server and operations entities, no client entities |
| Entities with opt-in | 54 entities, including 13 client entities for one test account |
| Opt-out | 41 entities; client entities are removed again |
| Service | `keyhelp.unban_ip` executed successfully |
| Test entry | fully removed after verification |

> [!IMPORTANT]
> The live check took place on a separate, explicitly authorised development system running Home Assistant 2026.11.3. The current state was deployed there and verified by file hash. Because the development system no longer had a KeyHelp config entry, the opt-in behaviour was checked with a temporary entry against a local mock endpoint and the entry was removed afterwards. Config flow, options flow, entities, services and deployment were therefore verified live; interoperability with a real KeyHelp server was not part of this live check. A production rollout was not part of the review.

<a id="en-audit-recommendations"></a>
## 8. Recommendations

**Before a release or deployment:**

1. Run the 68 regression tests in CI and deploy the verified state unchanged.
2. Before a production rollout, create a backup and rollback path, compare file hashes again and run `ha core check`.
3. Review the production-specific TLS and KeyHelp configuration, especially certificate verification and the API key IP allow-list.
4. After deployment, check the config entry, entities, services and logs; restore the previous state if anything looks wrong.

**Operations:**

- Restrict the API key in KeyHelp to the IP address of Home Assistant.
- Use HTTPS with a valid certificate; use HTTP and disabled TLS verification only on a trusted network.
- Protect `.storage` and backups like credentials; rotate the key if compromise is suspected.
- Share diagnostics only after review.
- Treat automations using `keyhelp.reboot_server` restrictively and guard against unintended calls.

<a id="en-audit-residual"></a>
## 9. Residual risk and assessment

For the intended operation on a trusted network, the risk is **acceptable but not free of residual risk**. There are no critical or high findings. The medium risks concern key storage and optional TLS protection; both are architectural or operational and can be managed through clear operating requirements.

The functional controls F-2 to F-4 are implemented and covered by tests. For broad production use, the state still needs to be deployed under control, checked by file hash and verified afterwards through logs, the entry, entities and services.

---

[Back to top](#de-audit)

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
