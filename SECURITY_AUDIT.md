<a id="de-audit"></a>
# Sicherheitsaudit – KeyHelp-Integration

**Deutsch** | [English](#en-audit)

Dieses Dokument bewertet die KeyHelp-Integration für Home Assistant aus Sicherheits- und Robustheitssicht. Es beschreibt behobene Befunde, akzeptierte Restrisiken und offene funktionale Randfälle. Vertrauliche Zugangsdaten und Produktions-Hostnamen werden nicht wiedergegeben.

| Feld | Wert |
| --- | --- |
| Datum | 1. Dezember 2026 |
| Prüfgegenstand | KeyHelp Integration, Version 0.1.0, KeyHelp API v2.15 |
| Codebasis | `2916359` (Sicherheitsfixes); Dokumentation danach |
| Live-System | `e951e35`; der Fixstand `2916359` war zum Prüfzeitpunkt nicht ausgerollt |
| Ergebnis | keine kritischen oder hohen Sicherheitslücken |
| Umfang | statische Prüfung, Tests und ausschließlich lesende Live-Prüfungen |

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

- **Behoben:** N-1 (API-Schlüssel im Formular), N-6 (Schlüssel bei Cross-Origin-Redirects), N-8 (verschluckte Fehler beim Löschen des Verlaufs), F-1 (unvollständige englische Übersetzungen).
- **Akzeptiert beziehungsweise entschärft:** M-1, M-2, N-2 bis N-5, N-7 und I-1.
- **Offen, funktional:** F-2, F-3 und F-4. Keiner dieser Punkte ist eine direkte Rechteausweitung.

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
- automatisierte Tests mit `pytest` und `pytest-homeassistant-custom-component`
- ausschließlich lesende Prüfung des Produktivsystems: API-Status, geladene Entitäten, Dienste, Protokolle und `ha core check`
- Abgleich des ausgerollten Stands über Dateihashes; keine Schreib-, Neustart-, Sperr- oder Löschaktion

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
| F-2 | Niedrig | Dienst mit explizit genanntem, nicht geladenem Eintrag | offen |
| F-3 | Niedrig | Langsamer Verbindungstest im Config-Flow | offen |
| F-4 | Niedrig | Ungültige Header-Zeichen im API-Schlüssel | offen |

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

**Status: offen.** Wird bei einem Dienstaufruf eine `config_entry`-ID angegeben, prüft die Auflösung Existenz und Domain, aber nicht den Ladezustand. Bei einem entladenen Eintrag kann der Zugriff auf `runtime_data` einen `AttributeError` auslösen.

**Auswirkung:** Statt einer verständlichen Dienstvalidierung erscheint ein interner Fehler. **Empfohlene Behebung:** Ladezustand prüfen und eine `ServiceValidationError` mit klarer Meldung ausgeben; einen Regressionstest ergänzen.

### F-3 – Langsamer Verbindungstest im Config-Flow

**Status: offen, nicht sicherheitskritisch.** Der Verbindungstest verwendet standardmäßig Wiederholungen und einen langen Timeout. Bei einem nicht erreichbaren Server kann die Oberfläche dadurch etwa 94 Sekunden warten (drei Versuche à 30 Sekunden plus Wartezeiten).

**Auswirkung:** Die Einrichtung wirkt lange blockiert. **Empfohlene Behebung:** Für den ersten Test Wiederholungen deaktivieren und einen kürzeren Timeout verwenden; danach den normalen Client konfigurieren.

### F-4 – API-Schlüssel mit ungültigen Header-Zeichen

**Status: offen, gering.** Enthält der API-Schlüssel Zeichen, die aiohttp in einem HTTP-Header nicht akzeptiert, kann ein `ValueError` außerhalb der behandelten `KeyHelpError`-Pfade auftreten.

**Auswirkung:** Der Config-Flow oder eine Anfrage kann mit einem unerwarteten Fehler abbrechen. **Empfohlene Behebung:** Schlüssel vor der Verwendung validieren und `ValueError` in eine verständliche Validierungs- beziehungsweise API-Fehlermeldung übersetzen.

<a id="de-audit-verification"></a>
## 7. Durchgeführte Prüfungen

| Prüfung | Ergebnis |
| --- | --- |
| Testsuite | **58 Tests bestanden** |
| Python-Kompilierung | erfolgreich |
| Abhängigkeiten | `pip check` ohne gebrochene Anforderungen |
| JSON-Dateien | 5 von 5 gültig |
| Übersetzungs-Parität | `strings.json`, Deutsch und Englisch schlüsselgleich |
| Geheimnis-Suche | keine fest eingebauten Schlüssel oder Passwörter gefunden |
| Live-API | HTTP 200 auf dem API-Endpunkt |
| Config Entry | geladen |
| Entitäten | 40 KeyHelp-Entitäten, keine nicht verfügbar |
| Dienste | 4 Dienste registriert |
| Home-Assistant-Konfiguration | `ha core check` erfolgreich |
| Deployment-Abgleich | 17 von 17 Dateien hashgleich mit dem Live-Stand `e951e35` |

> [!IMPORTANT]
> Die Live-Prüfung erfolgte ausschließlich lesend. Der geprüfte Fixstand `2916359` war zum Prüfzeitpunkt **nicht** auf dem Produktivsystem ausgerollt. Die Live-Prüfung bestätigt daher den alten Stand `e951e35`, nicht die Wirksamkeit der Fixes im Produktivbetrieb.

<a id="de-audit-recommendations"></a>
## 8. Empfehlungen

**Vor einem Release oder Deployment:**

1. F-2 beheben: Ladezustand des explizit genannten Eintrags prüfen und verständlich validieren.
2. F-3 beheben: Config-Flow-Test ohne Wiederholungen und mit kurzem Timeout ausführen.
3. F-4 beheben: API-Schlüssel validieren und `ValueError` kontrolliert behandeln.
4. Die Fixes N-1, N-6, N-8 und F-1 erst nach Freigabe, Backup und Deployment-Prüfung ausrollen.

**Betrieb:**

- API-Schlüssel in KeyHelp auf die IP-Adresse von Home Assistant beschränken.
- HTTPS mit gültigem Zertifikat verwenden; HTTP und deaktivierte TLS-Prüfung nur in einem vertrauenswürdigen Netz.
- `.storage` und Backups wie Zugangsdaten schützen; Schlüssel bei Verdacht rotieren.
- Diagnosedaten nur nach Prüfung weitergeben.
- Automationen mit `keyhelp.reboot_server` restriktiv behandeln und gegen unbeabsichtigte Aufrufe absichern.

<a id="de-audit-residual"></a>
## 9. Restrisiko und Bewertung

Für den vorgesehenen Betrieb in einem vertrauenswürdigen Netz ist das Risiko **akzeptabel, aber nicht frei von Restrisiken**. Es gibt keine kritischen oder hohen Befunde. Die mittleren Risiken betreffen die Speicherung des Schlüssels und den optionalen TLS-Schutz; beide sind architektonisch beziehungsweise betrieblich bedingt und durch klare Betriebsauflagen beherrschbar.

Die offenen funktionalen Befunde F-2 bis F-4 sind keine direkten Sicherheitslücken, sollten aber vor einem breiten Release behoben werden. Die Integration sollte erst dann als produktionsreif für alle Benutzer gelten, wenn diese Punkte geschlossen und der Fixstand kontrolliert ausgerollt ist.

---

<a id="en-audit"></a>
# Security Audit – KeyHelp Integration

[Deutsch](#de-audit) | **English**

This document assesses the KeyHelp integration for Home Assistant from a security and robustness perspective. It describes fixed findings, accepted residual risks and open functional edge cases. Confidential credentials and production hostnames are not reproduced.

| Field | Value |
| --- | --- |
| Date | 1 December 2026 |
| Subject | KeyHelp integration, version 0.1.0, KeyHelp API v2.15 |
| Code base | `2916359` (security fixes); documentation afterwards |
| Live system | `e951e35`; the fixed code `2916359` was not deployed at audit time |
| Result | no critical or high security vulnerabilities |
| Scope | static review, tests and read-only live checks only |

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

- **Fixed:** N-1 (API key in the form), N-6 (key on cross-origin redirects), N-8 (swallowed history deletion errors), F-1 (incomplete English translations).
- **Accepted or mitigated:** M-1, M-2, N-2 through N-5, N-7 and I-1.
- **Open, functional:** F-2, F-3 and F-4. None of these is a direct privilege escalation.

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
- automated tests with `pytest` and `pytest-homeassistant-custom-component`
- read-only checks of the production system: API status, loaded entities, services, logs and `ha core check`
- deployment comparison through file hashes; no write, restart, suspension or deletion action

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
| F-2 | Low | Service with an explicitly named, unloaded entry | open |
| F-3 | Low | Slow connection test in the config flow | open |
| F-4 | Low | Invalid header characters in the API key | open |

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

**Status: open.** When a service call specifies a `config_entry` ID, resolution checks existence and domain but not the load state. For an unloaded entry, accessing `runtime_data` can raise an `AttributeError`.

**Impact:** An internal error appears instead of clear service validation. **Recommended fix:** Check the load state and raise a `ServiceValidationError` with a clear message; add a regression test.

### F-3 – Slow connection test in the config flow

**Status: open, not security-critical.** The connection test uses retries and a long timeout by default. With an unreachable server, the UI can wait about 94 seconds (three attempts of 30 seconds plus delays).

**Impact:** Setup appears blocked for a long time. **Recommended fix:** Disable retries and use a shorter timeout for the first test; configure the normal client afterwards.

### F-4 – API key with invalid header characters

**Status: open, low.** If the API key contains characters that aiohttp does not accept in an HTTP header, a `ValueError` can occur outside the handled `KeyHelpError` paths.

**Impact:** The config flow or a request can abort with an unexpected error. **Recommended fix:** Validate the key before use and translate `ValueError` into a clear validation or API error.

<a id="en-audit-verification"></a>
## 7. Verification

| Check | Result |
| --- | --- |
| Test suite | **58 tests passed** |
| Python compilation | successful |
| Dependencies | `pip check` without broken requirements |
| JSON files | 5 of 5 valid |
| Translation parity | `strings.json`, German and English have identical keys |
| Secret scan | no hard-coded keys or passwords found |
| Live API | HTTP 200 on the API endpoint |
| Config entry | loaded |
| Entities | 40 KeyHelp entities, none unavailable |
| Services | 4 services registered |
| Home Assistant configuration | `ha core check` successful |
| Deployment comparison | 17 of 17 files hash-equal to live `e951e35` |

> [!IMPORTANT]
> The live check was read-only. The audited fix level `2916359` was **not** deployed to the production system at audit time. The live check therefore confirms the old `e951e35` state, not the effectiveness of the fixes in production.

<a id="en-audit-recommendations"></a>
## 8. Recommendations

**Before a release or deployment:**

1. Fix F-2: validate the load state of an explicitly named entry and return a clear validation error.
2. Fix F-3: run the config-flow test without retries and with a short timeout.
3. Fix F-4: validate the API key and handle `ValueError` in a controlled way.
4. Deploy N-1, N-6, N-8 and F-1 only after approval, backup and deployment verification.

**Operations:**

- Restrict the API key in KeyHelp to the IP address of Home Assistant.
- Use HTTPS with a valid certificate; use HTTP and disabled TLS verification only on a trusted network.
- Protect `.storage` and backups like credentials; rotate the key if compromise is suspected.
- Share diagnostics only after review.
- Treat automations using `keyhelp.reboot_server` restrictively and guard against unintended calls.

<a id="en-audit-residual"></a>
## 9. Residual risk and assessment

For the intended operation on a trusted network, the risk is **acceptable but not free of residual risk**. There are no critical or high findings. The medium risks concern key storage and optional TLS protection; both are architectural or operational and can be managed through clear operating requirements.

The open functional findings F-2 through F-4 are not direct security vulnerabilities, but should be fixed before a broad release. The integration should be considered production-ready for all users only after these points are closed and the fixed code has been deployed under control.

---

[Back to top](#de-audit)
