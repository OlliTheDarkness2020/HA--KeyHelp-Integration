<a id="de-audit"></a>
# Sicherheitsaudit – KeyHelp-Integration

**Deutsch** | [English](#en-audit)

Dieses Dokument bewertet die KeyHelp-Integration für Home Assistant aus Sicherheits- und Robustheitssicht. Es beschreibt behobene Befunde, akzeptierte Restrisiken und funktionale Randfälle. Vertrauliche Zugangsdaten und Produktions-Hostnamen werden nicht wiedergegeben.

| Feld | Wert |
| --- | --- |
| Datum | 2. Dezember 2026 |
| Prüfgegenstand | KeyHelp Integration, Version 0.1.0, KeyHelp API v2.15 |
| Codebasis | `90d6ddc` (Fixes F-2 bis F-4); Dokumentation danach |
| Live-System | `90d6ddc` auf einem separaten Entwicklungssystem; keine Produktionsinbetriebnahme |
| Ergebnis | keine kritischen oder hohen Sicherheitslücken; F-2 bis F-4 behoben und live verifiziert |
| Umfang | statische Prüfung, 64 Tests und kontrollierte Live-Prüfungen auf dem Entwicklungssystem |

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

- **Behoben:** N-1 (API-Schlüssel im Formular), N-6 (Schlüssel bei Cross-Origin-Redirects), N-8 (verschluckte Fehler beim Löschen des Verlaufs), F-1 (unvollständige englische Übersetzungen), F-2 (explizit entladener Eintrag), F-3 (langsamer Verbindungstest) und F-4 (Steuerzeichen im API-Schlüssel).
- **Akzeptiert beziehungsweise entschärft:** M-1, M-2, N-2 bis N-5, N-7 und I-1.
- **Live verifiziert:** F-2 bis F-4 auf einem separaten Entwicklungssystem mit Home Assistant 2026.11.3; es verbleiben keine offenen funktionalen Befunde.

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
- automatisierte Tests mit `pytest` und `pytest-homeassistant-custom-component` (64 Tests)
- kontrollierte Live-Prüfungen auf einem separaten, ausdrücklich freigegebenen Entwicklungssystem: Deployment, Neustart, Deaktivieren und Reaktivieren des Eintrags, Config-Flow-Tests; keine Produktion
- Abgleich des ausgerollten Stands über Dateihashes (17 von 17 Dateien)

<a id="de-audit-trust"></a>
## 3. Vertrauensmodell

Die Integration geht von folgenden Annahmen aus:

- Der KeyHelp-Server und der Home-Assistant-Host sind vertrauenswürdig.
- Der API-Schlüssel gehört zu einem administrativen oder ausreichend berechtigten KeyHelp-Benutzer.
- Nur Home-Assistant-Administratoren richten die Integration ein oder ändern die Optionen.
- Normale Home-Assistant-Benutzer dürfen die administrativen KeyHelp-Dienste nicht aufrufen.
- TLS schützt die Verbindung, sofern die Zertifikatsprüfung nicht bewusst deaktiviert wurde.

Der API-Schlüssel ist das zentrale Geheimnis. Wer ihn besitzt, kann im Rahmen der KeyHelp-API-Rechte lesen und schreiben. Die Integration kann diese Rechte nicht weiter einschränken.

<a id="de-audit-overview"></a>
## 4. Befundübersicht

### Sicherheitsbefunde

| ID | Schweregrad | Befund | Status |
| --- | --- | --- | --- |
| M-1 | Mittel | API-Schlüssel im Klartext in `.storage` und Backups | akzeptiert |
| M-2 | Mittel | TLS-Prüfung abschaltbar, HTTP erlaubt | akzeptiert, entschärft |
| N-1 | Niedrig | API-Schlüssel im Reconfigure-Formular vorausgefüllt und unmaskiert | behoben |
| N-2 | Niedrig | Frei wählbarer Host und SSRF-Fläche | akzeptiert |
| N-3 | Niedrig | Personen- und Betriebsdaten in Diagnose und Attributen | akzeptiert |
| N-4 | Niedrig | Anmelde-URL als sensibles Trägertoken | akzeptiert |
| N-5 | Niedrig | Destruktiver Neustart-Dienst und Automationen | akzeptiert, dokumentiert |
| N-6 | Niedrig | `X-API-Key` bei Cross-Origin-Redirects | behoben |
| N-7 | Niedrig | Unbegrenzte Antwortgröße | akzeptiert |
| N-8 | Niedrig | Fehlgeschlagene Verlaufslöschung wird verschluckt | behoben |
| I-1 | Info | Wiederholung von DELETE kann 404 melden | akzeptiert |

### Funktionale Randbefunde

| ID | Schweregrad | Befund | Status |
| --- | --- | --- | --- |
| F-1 | Niedrig | Englische Übersetzungen unvollständig | behoben |
| F-2 | Niedrig | Dienst mit explizit genanntem, nicht geladenem Eintrag | behoben |
| F-3 | Niedrig | Langsamer Verbindungstest im Config-Flow | behoben |
| F-4 | Niedrig | Ungültige Header-Zeichen im API-Schlüssel | behoben |

<a id="de-audit-security"></a>
## 5. Sicherheitsbefunde im Detail

### M-1 – API-Schlüssel im Klartext gespeichert

**Status: akzeptiert.** Home Assistant speichert Konfigurationseinträge in `.storage/core.config_entries`. Der API-Schlüssel liegt dort und in Home-Assistant-Backups im Klartext. Das ist ein Standardverhalten von Home Assistant und keine Besonderheit dieser Integration.

**Auswirkung:** Wer Zugriff auf das Dateisystem oder ein Backup erlangt, erhält auch den KeyHelp-Schlüssel. **Maßnahme:** Backups und `.storage` wie Zugangsdaten schützen, Rechte minimieren und den Schlüssel bei Verdacht in KeyHelp rotieren.

### M-2 – TLS-Prüfung abschaltbar, HTTP erlaubt

**Status: akzeptiert, entschärft.** Die Option `SSL-Zertifikat prüfen` ist standardmäßig aktiv. Wird sie deaktiviert oder HTTP verwendet, protokolliert die Integration eine Warnung. Ein Angreifer im Netzpfad könnte den Schlüssel und die API-Antworten auslesen oder verändern.

**Auswirkung:** Vertraulichkeit und Integrität hängen vom Netz ab. **Maßnahme:** HTTPS mit gültigem Zertifikat verwenden; die Prüfung nur bei einem vertrauenswürdigen, selbstsignierten Zertifikat deaktivieren. HTTP nur in einem isolierten Netz.

### N-1 – API-Schlüssel im Reconfigure-Formular

**Status: behoben.** Das Formular verwendet ein maskiertes Passwortfeld und füllt den Schlüssel nicht mehr vor. Beim Reconfigure kann das Feld leer bleiben; dann bleibt der gespeicherte Schlüssel erhalten.

**Auswirkung vor der Behebung:** Der Schlüssel konnte im Browser oder in einem Formular-Snapshot sichtbar werden. **Verifikation:** Tests prüfen die Maskierung, das Fehlen einer Vorbelegung und die Beibehaltung des Schlüssels bei leerem Feld.

### N-2 – Frei wählbarer Host und SSRF-Fläche

**Status: akzeptiert.** Ein Home-Assistant-Administrator kann eine beliebige interne oder externe URL als Host eintragen. Die Integration sendet dort GET-Anfragen mit dem API-Schlüssel und kann so interne Dienste erreichen.

**Auswirkung:** Ein bereits privilegierter Administrator kann SSRF-artige Anfragen auslösen. Normale Benutzer können die Konfiguration nicht ändern. **Maßnahme:** Konfigurationsrechte auf vertrauenswürdige Administratoren beschränken; Host-Eingaben nicht aus ungeprüften Quellen übernehmen.

### N-3 – Personen- und Betriebsdaten in Diagnose und Attributen

**Status: akzeptiert.** Die Diagnose redigiert bekannte Geheimnisfelder, enthält aber weiterhin Kunden-, Server- und Fail2Ban-Daten. Auch Entitätsattribute können IP-Adressen und Kontodaten enthalten.

**Auswirkung:** Beim Teilen von Diagnosen können personenbezogene oder betriebliche Informationen offengelegt werden. **Maßnahme:** Diagnosen nur bewusst und nach Prüfung weitergeben; Zugriff auf Home-Assistant-Daten beschränken.

### N-4 – Anmelde-URL als sensibles Trägertoken

**Status: akzeptiert.** `keyhelp.create_login_url` erzeugt eine 60 Minuten gültige Anmelde-URL. Die URL wird als Dienstantwort zurückgegeben und nicht protokolliert.

**Auswirkung:** Wer die URL erhält, kann sich als Kunde anmelden. **Maßnahme:** URL nicht persistieren, nicht in Benachrichtigungen oder Logs schreiben und nur an den vorgesehenen Empfänger übergeben.

### N-5 – Destruktiver Neustart-Dienst und Automationen

**Status: akzeptiert, dokumentiert.** `keyhelp.reboot_server` ist ein administrativer Dienst und startet den Server nach vier Sekunden neu. Aufrufe aus Automationen oder systeminternen Kontexten haben keinen Benutzerkontext und können die Administrationsprüfung umgehen.

**Auswirkung:** Eine fehlerhafte Automation kann den Server unerwartet neu starten. **Maßnahme:** Automationen mit diesem Dienst restriktiv behandeln, Bedingungen und Freigaben ergänzen und den Dienst nicht unbeaufsichtigt freigeben.

### N-6 – `X-API-Key` bei Cross-Origin-Redirects

**Status: behoben.** Der API-Client folgt keinen Redirects mehr und behandelt 3xx-Antworten als Fehler. aiohttp entfernt bei Cross-Origin-Redirects nur `Authorization`, nicht den benutzerdefinierten Header `X-API-Key`.

**Auswirkung vor der Behebung:** Ein Redirect zu einem fremden Host hätte den Schlüssel offenlegen können. **Verifikation:** Ein Test stellt sicher, dass das Redirect-Ziel nicht kontaktiert wird.

### N-7 – Unbegrenzte Antwortgröße

**Status: akzeptiert.** Die Antwort wird vollständig als Text gelesen, bevor sie verarbeitet wird. Es gibt keine explizite Obergrenze.

**Auswirkung:** Ein kompromittierter oder fehlerhafter Server könnte den Speicher von Home Assistant belasten. **Bewertung:** Der Server ist Teil des Vertrauensmodells; das Risiko wird für den vorgesehenen Betrieb akzeptiert.

### N-8 – Fehlgeschlagene Verlaufslöschung

**Status: behoben.** Die Löschfunktion meldet Erfolg oder Fehler als Boolean. Bei einem Fehler erstellt die Integration eine persistente Benachrichtigung; bei Erfolg wird eine frühere Benachrichtigung entfernt.

**Auswirkung vor der Behebung:** Ein fehlgeschlagenes Löschen konnte unbemerkt bleiben. **Verifikation:** Tests decken den Fehlerfall und die ausstehenden Purge-IDs ab.

### I-1 – Wiederholung von DELETE

**Status: akzeptiert.** DELETE wird bei bestimmten Serverfehlern wiederholt. Ist die erste Löschung bereits erfolgreich gewesen, kann die Wiederholung mit 404 antworten, obwohl das Ziel gelöscht ist.

**Auswirkung:** Der Benutzer sieht einen Fehler, obwohl die Aktion erfolgreich war. **Bewertung:** Gering; die Daten sind konsistent, nur die Rückmeldung kann irreführend sein.

<a id="de-audit-functional"></a>
## 6. Funktionale Randbefunde

### F-1 – Englische Übersetzungen unvollständig

**Status: behoben.** `strings.json`, `translations/de.json` und `translations/en.json` enthalten dieselben Blatt-Schlüssel. Ein Test vergleicht die Schlüssel und verhindert erneute Lücken. Nicht Teil dieses Befunds ist die fest codierte deutsche Verlaufsbenachrichtigung in `history.py`; sie bleibt ein bekannter i18n-Restpunkt.

### F-2 – Dienst mit explizitem, nicht geladenem Eintrag

**Status: behoben.** `_resolve_entry()` prüft bei einem explizit genannten Eintrag jetzt `entry.state is ConfigEntryState.LOADED`. Ist der Eintrag nicht geladen, löst die Auflösung eine `ServiceValidationError` mit der Meldung `KeyHelp config entry is not loaded: <entry_id>` aus. Der Aufrufer erhält dadurch einen kontrollierten `service_validation_error` statt eines `AttributeError`.

**Auswirkung vor der Behebung:** Statt einer verständlichen Dienstvalidierung erschien ein interner Fehler. **Verifikation:** Auf dem Entwicklungssystem wurde der Eintrag deaktiviert, der Dienst aufgerufen und die klare Validierungsmeldung empfangen; anschließend wurde der Eintrag erfolgreich reaktiviert. Ein Regressionstest deckt den Fall ab.

### F-3 – Langsamer Verbindungstest im Config-Flow

**Status: behoben, nicht sicherheitskritisch.** Der Config-Flow erzeugt den Prüf-Client mit `FIRST_REFRESH_TIMEOUT` (15 Sekunden) und setzt `retry = False`. Der erste Verbindungstest führt damit genau einen Versuch aus; erst der reguläre Client nach erfolgreicher Einrichtung verwendet den normalen 30-Sekunden-Timeout und die Wiederholungslogik.

**Auswirkung vor der Behebung:** Die Einrichtung konnte bei einem nicht erreichbaren Server mehrere Minuten blockiert wirken; live wurden rund 133 Sekunden beobachtet. **Verifikation:** Mit einem nicht erreichbaren Testhost erschien die Fehlermeldung nach **15,3 Sekunden**. Ein Test stellt sicher, dass nur eine Anfrage gesendet, `retry` deaktiviert und der 15-Sekunden-Timeout verwendet wird.

### F-4 – API-Schlüssel mit ungültigen Header-Zeichen

**Status: behoben, gering.** Der `KeyHelpClient` validiert den Schlüssel vor dem ersten Request. Nicht-Strings sowie Zeichen mit `ord < 0x20` oder `ord == 0x7F` lösen `KeyHelpInvalidApiKey` aus. Der Config-Flow fängt diese Ausnahme vor dem allgemeinen `ValueError` ab und liefert `{"base": "invalid_api_key"}`.

**Auswirkung vor der Behebung:** Der Config-Flow oder eine Anfrage konnte mit einem unerwarteten `ValueError` abbrechen. **Verifikation:** Auf dem Entwicklungssystem wurden ein Zeilenumbruch und ein `0x01`-Steuerzeichen im Schlüssel über den Config-Flow eingespeist; beide Male erschien `invalid_api_key`, ohne dass eine KeyHelp-Anfrage gesendet wurde. Parameterisierte Tests decken Zeilenumbruch, Wagenrücklauf und Nullbyte ab.

<a id="de-audit-verification"></a>
## 7. Durchgeführte Prüfungen

| Prüfung | Ergebnis |
| --- | --- |
| Testsuite | **64 Tests bestanden** |
| Python-Kompilierung | erfolgreich |
| Abhängigkeiten | `pip check` ohne gebrochene Anforderungen |
| JSON-Dateien | 5 von 5 gültig |
| Übersetzungs-Parität | `strings.json`, Deutsch und Englisch schlüsselgleich |
| Geheimnis-Suche | keine fest eingebauten Schlüssel oder Passwörter gefunden |
| Live-API | erfolgreicher KeyHelp-API-Aufruf über den geladenen Eintrag |
| Config Entry | geladen; ein KeyHelp-Eintrag |
| Entitäten | 41 registriert, 40 mit Zustand, keine nicht verfügbar |
| Dienste | 4 Dienste registriert |
| Home-Assistant-Konfiguration | `ha core check` erfolgreich |
| Deployment-Abgleich | 17 von 17 Dateien hashgleich mit `90d6ddc` auf dem Entwicklungssystem |
| Live-Retest F-2 | deaktivierter Eintrag liefert `service_validation_error`; Reaktivierung erfolgreich |
| Live-Retest F-3 | nicht erreichbarer Host liefert die Fehlermeldung nach 15,3 Sekunden |
| Live-Retest F-4 | Steuerzeichen im Schlüssel liefert `invalid_api_key` |

> [!IMPORTANT]
> Die Live-Prüfung erfolgte auf einem separaten, ausdrücklich freigegebenen Entwicklungssystem mit Home Assistant 2026.11.3. Der Fixstand `90d6ddc` wurde dort ausgerollt, per Dateihash geprüft und F-2 bis F-4 wurden erneut getestet. Eine Produktionsinbetriebnahme war nicht Teil der Prüfung.

<a id="de-audit-recommendations"></a>
## 8. Empfehlungen

**Vor einem Release oder Deployment:**

1. Die 64 Regressionstests in der CI ausführen und den geprüften Stand `90d6ddc` unverändert deployen.
2. Vor dem Produktionsrollout Backup und Rückweg anlegen, Dateihashes erneut abgleichen und `ha core check` ausführen.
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

Die zuvor offenen funktionalen Befunde F-2 bis F-4 sind behoben und auf dem Entwicklungssystem verifiziert. Sie waren keine direkten Sicherheitslücken. Für einen breiten Produktionseinsatz bleibt der Fixstand kontrolliert auszurollen, per Dateihash zu prüfen und anschließend anhand von Logs, Eintrag, Entitäten und Diensten zu verifizieren.

---

<a id="en-audit"></a>
# Security Audit – KeyHelp Integration

[Deutsch](#de-audit) | **English**

This document assesses the KeyHelp integration for Home Assistant from a security and robustness perspective. It describes fixed findings, accepted residual risks and functional edge cases. Confidential credentials and production hostnames are not reproduced.

| Field | Value |
| --- | --- |
| Date | 2 December 2026 |
| Subject | KeyHelp integration, version 0.1.0, KeyHelp API v2.15 |
| Code base | `90d6ddc` (F-2 to F-4 fixes); documentation afterwards |
| Live system | `90d6ddc` on a separate development system; no production rollout |
| Result | no critical or high security vulnerabilities; F-2 to F-4 fixed and live-verified |
| Scope | static review, 64 tests and controlled live checks on the development system |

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

- **Fixed:** N-1 (API key in the form), N-6 (key on cross-origin redirects), N-8 (swallowed history deletion errors), F-1 (incomplete English translations), F-2 (explicitly unloaded entry), F-3 (slow connection test) and F-4 (control characters in the API key).
- **Accepted or mitigated:** M-1, M-2, N-2 through N-5, N-7 and I-1.
- **Live-verified:** F-2 to F-4 on a separate development system running Home Assistant 2026.11.3; no open functional findings remain.

Normal Home Assistant users gain no direct privilege escalation: write services are registered as administrative services. Automations and system calls without a user context can bypass this check; the difference is documented and should be considered when granting automation permissions.

<a id="en-audit-scope"></a>
## 2. Scope and methodology

**In scope:**

- `custom_components/keyhelp/`, including the API client, config and options flow, coordinators, entity structure, registry helpers, services, diagnostics and translations
- related tests under `tests/`
- behaviour on errors, timeouts, redirects and unloading or disabling

**Out of scope:**

- Home Assistant core, the aiohttp implementation and the server operating system
- KeyHelp server configuration and hardening, web server, TLS termination and firewall
- penetration testing against the production server or active exploitation of findings

**Method:**

- manual review of security-relevant code paths
- automated tests with `pytest` and `pytest-homeassistant-custom-component` (64 tests)
- controlled live checks on a separate, explicitly authorised development system: deployment, restart, disabling and re-enabling the entry, config-flow tests; no production
- deployment comparison through file hashes (17 of 17 files)

<a id="en-audit-trust"></a>
## 3. Trust model

The integration assumes the following:

- The KeyHelp server and the Home Assistant host are trusted.
- The API key belongs to an administrative or sufficiently privileged KeyHelp user.
- Only Home Assistant administrators configure the integration or change its options.
- Regular Home Assistant users may not call the administrative KeyHelp services.
- TLS protects the connection unless certificate verification was deliberately disabled.

The API key is the central secret. Anyone who possesses it can read and write within the permissions of the KeyHelp API. The integration cannot restrict those permissions further.

<a id="en-audit-overview"></a>
## 4. Findings overview

### Security findings

| ID | Severity | Finding | Status |
| --- | --- | --- | --- |
| M-1 | Medium | API key stored in plain text in `.storage` and backups | accepted |
| M-2 | Medium | TLS verification can be disabled, HTTP allowed | accepted, mitigated |
| N-1 | Low | API key prefilled and unmasked in the reconfigure form | fixed |
| N-2 | Low | Arbitrary host and SSRF surface | accepted |
| N-3 | Low | Personal and operational data in diagnostics and attributes | accepted |
| N-4 | Low | Login URL as a sensitive bearer token | accepted |
| N-5 | Low | Destructive reboot service and automations | accepted, documented |
| N-6 | Low | `X-API-Key` on cross-origin redirects | fixed |
| N-7 | Low | Unbounded response size | accepted |
| N-8 | Low | Failed history deletion swallowed | fixed |
| I-1 | Info | DELETE retry can report 404 | accepted |

### Functional edge cases

| ID | Severity | Finding | Status |
| --- | --- | --- | --- |
| F-1 | Low | Incomplete English translations | fixed |
| F-2 | Low | Service with an explicitly named, unloaded entry | fixed |
| F-3 | Low | Slow connection test in the config flow | fixed |
| F-4 | Low | Invalid header characters in the API key | fixed |

<a id="en-audit-security"></a>
## 5. Detailed security findings

### M-1 – API key stored in plain text

**Status: accepted.** Home Assistant stores config entries in `.storage/core.config_entries`. The API key is stored there and in Home Assistant backups in plain text. This is standard Home Assistant behaviour, not specific to this integration.

**Impact:** Anyone with access to the file system or a backup also obtains the KeyHelp key. **Action:** Protect backups and `.storage` like credentials, minimise access and rotate the key in KeyHelp if compromise is suspected.

### M-2 – TLS verification can be disabled, HTTP allowed

**Status: accepted, mitigated.** The `Verify SSL certificate` option is enabled by default. If it is disabled or HTTP is used, the integration logs a warning. An attacker on the network path could read or modify the key and API responses.

**Impact:** Confidentiality and integrity depend on the network. **Action:** Use HTTPS with a valid certificate; disable verification only for a trusted, self-signed certificate. Use HTTP only on an isolated network.

### N-1 – API key in the reconfigure form

**Status: fixed.** The form uses a masked password field and no longer prefills the key. The field may be left blank during reconfiguration; the stored key is then retained.

**Impact before the fix:** The key could become visible in the browser or a form snapshot. **Verification:** Tests check masking, the absence of a prefill and retention of the key when the field is blank.

### N-2 – Arbitrary host and SSRF surface

**Status: accepted.** A Home Assistant administrator can enter any internal or external URL as the host. The integration sends GET requests with the API key to that address and can therefore reach internal services.

**Impact:** An already privileged administrator can trigger SSRF-like requests. Regular users cannot change the configuration. **Action:** Restrict configuration rights to trusted administrators; do not take host input from untrusted sources.

### N-3 – Personal and operational data in diagnostics and attributes

**Status: accepted.** Diagnostics redact known secret fields but still contain client, server and Fail2Ban data. Entity attributes can also contain IP addresses and account data.

**Impact:** Sharing diagnostics can disclose personal or operational information. **Action:** Share diagnostics deliberately and only after review; restrict access to Home Assistant data.

### N-4 – Login URL as a sensitive bearer token

**Status: accepted.** `keyhelp.create_login_url` creates a login URL valid for 60 minutes. The URL is returned as a service response and is not logged.

**Impact:** Anyone who receives the URL can sign in as the client. **Action:** Do not persist the URL, do not write it to notifications or logs, and pass it only to the intended recipient.

### N-5 – Destructive reboot service and automations

**Status: accepted, documented.** `keyhelp.reboot_server` is an administrative service and reboots the server after four seconds. Calls from automations or system contexts have no user context and can bypass the administrative check.

**Impact:** A faulty automation can reboot the server unexpectedly. **Action:** Treat automations using this service restrictively, add conditions and approvals, and do not expose the service without supervision.

### N-6 – `X-API-Key` on cross-origin redirects

**Status: fixed.** The API client no longer follows redirects and treats 3xx responses as errors. On cross-origin redirects, aiohttp removes only `Authorization`, not the custom `X-API-Key` header.

**Impact before the fix:** A redirect to a foreign host could have exposed the key. **Verification:** A test ensures that the redirect target is not contacted.

### N-7 – Unbounded response size

**Status: accepted.** The response is read completely as text before processing. There is no explicit upper limit.

**Impact:** A compromised or faulty server could strain Home Assistant memory. **Assessment:** The server is part of the trust model; the risk is accepted for the intended deployment.

### N-8 – Failed history deletion

**Status: fixed.** The deletion function returns success or failure as a Boolean. On failure, the integration creates a persistent notification; on success, it dismisses an earlier notification.

**Impact before the fix:** A failed deletion could go unnoticed. **Verification:** Tests cover the failure case and the pending purge IDs.

### I-1 – DELETE retry

**Status: accepted.** DELETE is retried on certain server errors. If the first deletion already succeeded, the retry may return 404 even though the target is gone.

**Impact:** The user sees an error although the action succeeded. **Assessment:** Low; the data is consistent, but the response can be misleading.

<a id="en-audit-functional"></a>
## 6. Functional edge cases

### F-1 – Incomplete English translations

**Status: fixed.** `strings.json`, `translations/de.json` and `translations/en.json` contain the same leaf keys. A test compares the keys and prevents new gaps. The hard-coded German history notification in `history.py` is outside this finding and remains a known i18n gap.

### F-2 – Service with an explicitly named, unloaded entry

**Status: fixed.** For an explicitly named entry, `_resolve_entry()` now checks `entry.state is ConfigEntryState.LOADED`. If the entry is not loaded, resolution raises a `ServiceValidationError` with the message `KeyHelp config entry is not loaded: <entry_id>`. The caller therefore receives a controlled `service_validation_error` instead of an `AttributeError`.

**Impact before the fix:** An internal error appeared instead of clear service validation. **Verification:** On the development system, the entry was disabled, the service was called and the clear validation message was returned; the entry was then successfully re-enabled. A regression test covers this case.

### F-3 – Slow connection test in the config flow

**Status: fixed, not security-critical.** The config flow builds the validation client with `FIRST_REFRESH_TIMEOUT` (15 seconds) and sets `retry = False`. The initial connection test therefore performs exactly one attempt; only the regular client after successful setup uses the normal 30-second timeout and retry logic.

**Impact before the fix:** Setup could appear blocked for several minutes when the server was unreachable; approximately 133 seconds were observed live. **Verification:** With an unreachable test host, the error message appeared after **15.3 seconds**. A test ensures that exactly one request is sent, `retry` is disabled and the 15-second timeout is used.

### F-4 – API key with invalid header characters

**Status: fixed, low.** `KeyHelpClient` validates the key before the first request. Non-strings and characters with `ord < 0x20` or `ord == 0x7F` raise `KeyHelpInvalidApiKey`. The config flow catches this exception before the generic `ValueError` and returns `{"base": "invalid_api_key"}`.

**Impact before the fix:** The config flow or a request could abort with an unexpected `ValueError`. **Verification:** On the development system, a newline and a `0x01` control character were submitted as the API key through the config flow; both returned `invalid_api_key` without sending a KeyHelp request. Parameterised tests cover newline, carriage return and null byte.

<a id="en-audit-verification"></a>
## 7. Verification

| Check | Result |
| --- | --- |
| Test suite | **64 tests passed** |
| Python compilation | successful |
| Dependencies | `pip check` without broken requirements |
| JSON files | 5 of 5 valid |
| Translation parity | `strings.json`, German and English have identical keys |
| Secret scan | no hard-coded keys or passwords found |
| Live API | successful KeyHelp API call through the loaded entry |
| Config entry | loaded; one KeyHelp entry |
| Entities | 41 registered, 40 with state, none unavailable |
| Services | 4 services registered |
| Home Assistant configuration | `ha core check` successful |
| Deployment comparison | 17 of 17 files hash-equal to `90d6ddc` on the development system |
| Live retest F-2 | disabled entry returns `service_validation_error`; re-enable succeeds |
| Live retest F-3 | unreachable host returns the error after 15.3 seconds |
| Live retest F-4 | control character in the key returns `invalid_api_key` |

> [!IMPORTANT]
> The live check took place on a separate, explicitly authorised development system running Home Assistant 2026.11.3. The fix level `90d6ddc` was deployed there, verified by file hash and F-2 to F-4 were retested. A production rollout was not part of the review.

<a id="en-audit-recommendations"></a>
## 8. Recommendations

**Before a release or deployment:**

1. Run the 64 regression tests in CI and deploy the verified `90d6ddc` state unchanged.
2. Before a production rollout, create a backup and rollback path, compare file hashes again and run `ha core check`.
3. Review the production-specific TLS and KeyHelp configuration, especially certificate verification and the API key's IP allow-list.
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

The previously open functional findings F-2 through F-4 are fixed and verified on the development system. They were not direct security vulnerabilities. For broad production use, the fix level still needs to be deployed under control, checked by file hash and verified afterwards through logs, the entry, entities and services.

---

[Back to top](#de-audit)

---

**Copyright 2026 - OlliTheDarkness2020**

Veröffentlicht durch SkriptFactory