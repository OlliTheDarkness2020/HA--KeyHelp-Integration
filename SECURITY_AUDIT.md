# Sicherheitsaudit – KeyHelp-Integration für Home Assistant

**Version:** 0.1.0 · **Commit:** `56ebc83` · **Datum:** 29.11.2026

**Prüfgegenstand:** `custom_components/keyhelp` (API-Client, Config-/Options-Flow, Koordinatoren,
Entitäten, Dienste, Diagnose, Verlaufslöschung) sowie die Einbindung in Home Assistant.

**Prüfumgebung:**

- Lokal: Home Assistant 2026.2.3, Python 3.13.18, pytest 46 Tests
- Live: Home Assistant 2026.11.3 (Supervised), KeyHelp-Integration als Custom Component
- KeyHelp-API: Live-System `root.skriptfactory.de` sowie ein lokaler Mock-Server für die
  reproduzierbaren Ende-zu-Ende-Tests

**Art der Prüfung:** Statische Codeanalyse, automatisierte Tests, Live-Erprobung der
Verlaufslogik und der Dienste. Kein Penetrationstest, kein Audit des KeyHelp-Servers und
keine Zertifizierung nach einem Standard (z. B. BSI, ISO 27001).

---

## 1. Ergebnis auf einen Blick

Die Integration enthält **keine kritischen oder hohen Schwachstellen**. Sie verwendet keine
externen Python-Abhängigkeiten, protokolliert den API-Schlüssel nicht und redigiert Secrets in
der Diagnose. Drei Punkte mit mittlerem Risiko betreffen den Umgang mit dem API-Schlüssel
(Klartextspeicherung, optionale TLS-Abschaltung, HTTP) sowie die Berechtigungen der Dienste.
Der letzte Punkt wurde im Rahmen dieses Audits **behoben**: Alle KeyHelp-Dienste sind jetzt
Administratoren vorbehalten.

| ID | Befund | Schwere | Status |
| --- | --- | --- | --- |
| M-1 | API-Schlüssel im Klartext in `.storage` und in HA-Backups | Mittel | akzeptiert (HA-Standard), dokumentiert |
| M-2 | TLS-Prüfung abschaltbar, `http://` erlaubt | Mittel | dokumentiert, Standard sicher |
| M-3 | Dienste waren für jeden HA-Benutzer aufrufbar | Mittel | **behoben** in `56ebc83` |
| N-1 | Interne Löschliste wird beim Setup ungeprüft an den Recorder gegeben | Niedrig | akzeptiert (Admin-äquivalent) |
| N-2 | Frei wählbarer Host (SSRF-Fläche) | Niedrig | akzeptiert (nur Admin) |
| N-3 | Zugangsdaten in der Host-URL werden nicht abgewiesen | Niedrig | offen (Empfehlung) |
| N-4 | Diagnose enthält personenbezogene Kundendaten | Niedrig | akzeptiert (Support-Artefakt) |
| N-5 | Login-URL ist ein sensibles Trägertoken | Niedrig | akzeptiert (Admin-only, kein Logging) |
| N-6 | Setup blockiert bei unerreichbarem Host bis zu ca. 94 s | Niedrig | offen (Empfehlung) |
| I-1 | Wiederholungen auch bei PUT/DELETE/POST | Info | akzeptiert |
| I-2 | `unique_id` bleibt beim Umkonfigurieren auf dem alten Host | Info | offen (Empfehlung) |
| I-3 | Veraltete `via_device`-API in älteren Builds | Info | im aktuellen Code behoben |
| I-4 | Dienste werden erst nach erfolgreichem Eintrags-Setup registriert | Info | offen (Empfehlung) |

---

## 2. Positiv festgestellt

- **Kein Secret-Logging:** Der API-Schlüssel wird ausschließlich im Header `X-API-Key`
  übertragen und taucht in keiner Logmeldung auf. Fehlermeldungen enthalten nur Statuscode
  und Servermeldung.
- **Diagnose redigiert Secrets:** `SECRET_KEYS` umfasst `api_key`, `password`, `password_hash`,
  `password_hash_os` und `private_key`; die Redaktion ist verschachtelt und wurde durch einen
  neuen Test (`tests/test_diagnostics.py`) abgesichert.
- **Keine externen Abhängigkeiten:** `manifest.json` deklariert keine `requirements`; genutzt
  werden nur HA-Bordmittel und `aiohttp` aus dem HA-Umfeld.
- **Keine Kommandoausführung, kein Dateizugriff auf Fremdpfade, keine Deserialisierung:**
  Die Integration spricht ausschließlich HTTP/JSON mit dem konfigurierten KeyHelp-Server.
- **Diensteingaben sind typisiert** (Voluptuous) und werden auf einen geladenen KeyHelp-Eintrag
  aufgelöst; bei mehreren Einträgen ist `config_entry` verpflichtend.
- **Verlaufslöschung ist bewusst destruktiv abgesichert:** Sie erfordert eine ausdrückliche
  Bestätigung, ist standardmäßig „nicht löschen“, betrifft nur die zuvor ermittelten
  Kunden-Entitäten und bricht den Setup nicht ab, wenn der Recorder fehlt oder die Löschung
  fehlschlägt.
- **TLS-Prüfung ist standardmäßig aktiv** (`DEFAULT_VERIFY_SSL = True`); die Deaktivierung ist
  eine bewusste Benutzerentscheidung.

---

## 3. Befunde

### M-1 – API-Schlüssel im Klartext gespeichert (Mittel, akzeptiert)

Der Schlüssel steht in `entry.data` und damit im Klartext in `.storage/core.config_entries`.
Das entspricht dem HA-Standard für Integrationsdaten. Jeder mit Lese- oder Backup-Zugriff auf
das HA-Dateisystem kann den Schlüssel lesen; HA-Backups enthalten ihn ebenfalls.

**Empfehlung:** KeyHelp-API-Schlüssel in KeyHelp auf die IP-Adresse von Home Assistant
beschränken, bei Verdacht rotieren und HA-Backups verschlüsselt und zugriffsgeschützt lagern.

### M-2 – TLS-Prüfung abschaltbar, HTTP erlaubt (Mittel, dokumentiert)

`verify_ssl: false` setzt `ssl=False` im aiohttp-Client; Zertifikats- und Hostnamenprüfung
entfallen dann vollständig. `normalize_base_url` akzeptiert außerdem `http://`, wodurch der
API-Schlüssel unverschlüsselt übertragen wird. Beides erfordert eine bewusste
Administratorentscheidung bei der Einrichtung; der Standard ist sicher (HTTPS, Prüfung an).

**Empfehlung:** HTTPS verwenden, `verify_ssl` nur bei bekanntem, selbstsigniertem Zertifikat
deaktivieren und den Schlüssel nach einer HTTP-Phase rotieren. Der README-Hinweis wurde
entsprechend ergänzt.

### M-3 – Dienste ohne Admin-Prüfung (Mittel, behoben)

Die Dienste `reboot_server`, `unban_ip`, `create_login_url` und `set_client_suspended` waren
normale HA-Dienste. Damit konnte **jeder HA-Benutzer**, der Dienste aufrufen darf, den Server
neu starten, IP-Sperren aufheben, Kundenkonten sperren und Anmelde-URLs erzeugen. Das ist eine
Rechteausweitung gegenüber der sonst üblichen Admin-Beschränkung vergleichbarer Dienste.

**Behebung:** Registrierung über `async_register_admin_service`; Aufrufe ohne Benutzerkontext
(z. B. Automationen, Skripte, interne Aufrufe) bleiben erlaubt, direkte Aufrufe durch
Nicht-Administratoren werden mit `Unauthorized` abgewiesen. Test:
`tests/test_services.py::test_services_require_admin`.

### N-1 – Ungeprüfte Löschliste beim Setup (Niedrig, akzeptiert)

Beim Setup ohne Kundenüberwachung werden die Entity-IDs aus der internen Option
`client_pending_purge_ids` an `recorder.purge_entities` und `async_clear_statistics`
übergeben. Die Liste wird nur auf `str` geprüft, nicht gegen ein Kunden-Präfix oder die
Registry. Wer die Option über die Admin-API oder `.storage` manipuliert, kann damit beliebige
Entity-Historien löschen. Da der Recorder seine Löschdienste selbst nur Administratoren
anbietet, entsteht dadurch keine zusätzliche Berechtigung – nur ein zusätzlicher Weg für
Administratoren.

**Empfehlung (Defense in Depth):** Beim Setup nur IDs akzeptieren, die dem Muster der zuvor
gespeicherten Kunden-Entitäten entsprechen, oder die Liste beim Schreiben signieren.

### N-2 – Frei wählbarer Host / SSRF-Fläche (Niedrig, akzeptiert)

Der Host ist frei wählbar, inklusive interner Adressen und beliebiger Ports. Die Integration
sendet den API-Schlüssel dorthin und stellt die Antwort als Sensoren bereit. Das ist nur durch
Administratoren konfigurierbar und für ein Selfhosting-Produkt beabsichtigt.

**Empfehlung:** In der Dokumentation darauf hinweisen, dass nur vertrauenswürdige Ziele
eingetragen werden; keine technische Einschränkung, weil KeyHelp typischerweise intern läuft.

### N-3 – Zugangsdaten in der Host-URL (Niedrig, offen)

`normalize_base_url` übernimmt den `netloc` unverändert. Eine Eingabe wie
`https://benutzer:passwort@panel.example.com` würde die Zugangsdaten in `entry.data.host`
speichern; die Diagnose redigiert nur Schlüssel aus `SECRET_KEYS`, `host` ist keiner davon.
Das Szenario setzt eine ungewöhnliche Eingabe durch einen Administrator voraus.

**Empfehlung:** `parts.username`/`parts.password` in `normalize_base_url` ablehnen und mit
`invalid_host` quittieren.

### N-4 – Personenbezogene Daten in der Diagnose (Niedrig, akzeptiert)

Die Diagnose enthält Kundenstammdaten (u. a. Benutzername, ggf. Name/E-Mail), Statistiken und
Traffic. Secrets sind redigiert, personenbezogene Daten nicht. Diagnosedateien werden bewusst
vom Benutzer erzeugt und für den Support bereitgestellt.

**Empfehlung:** In der Dokumentation darauf hinweisen, dass Diagnosedateien personenbezogene
Daten enthalten und nur mit passendem Empfängerkreis geteilt werden sollten.

### N-5 – Login-URL als sensibles Token (Niedrig, akzeptiert)

`create_login_url` liefert eine zeitlich begrenzte Anmelde-URL zurück. Die Integration
protokolliert sie nicht; sie kann aber in der aufrufenden Automation oder in Skript-Traces
landen. Seit der Behebung von M-3 ist der Aufruf Administratoren vorbehalten.

**Empfehlung:** URL nicht persistieren, nicht in Benachrichtigungen mit breitem Empfängerkreis
verwenden und die Gültigkeitsdauer in KeyHelp kurz halten.

### N-6 – Langsamer Setup bei unerreichbarem Host (Niedrig, offen)

Der Client verwendet 30 s Timeout und bis zu drei Versuche (Verzögerungen 1 s und 3 s). Bei
einem nicht erreichbaren Host blockiert der erste Refresh daher bis zu ca. 94 s; der
HA-Bootstrap wartet entsprechend (im Live-Test beobachtet). Das ist ein
Verfügbarkeits-, kein Vertraulichkeitsproblem.

**Empfehlung:** Für den ersten Refresh einen kürzeren Timeout (z. B. 10–15 s) oder einen
eigenen `async_timeout` verwenden; die längeren Timeouts nur für reguläre Polls.

### I-1 – Wiederholungen bei allen Methoden (Info, akzeptiert)

`_request` wiederholt bei Verbindungsfehlern/Timeouts und bei 500/502/503/504 unabhängig von
der HTTP-Methode. POST (Reboot) könnte dadurch doppelt ausgelöst werden; PUT (Kunde
aktualisieren) und DELETE (IP entsperren) sind idempotent. Im Live-Test wurden keine
Doppelwirkungen beobachtet.

### I-2 – `unique_id` beim Umkonfigurieren (Info, offen)

Beim Reconfigure-Flow bleibt die `unique_id` des Eintrags der alte Hostname. Der
Duplikatschutz greift dadurch für den neuen Host nur gegenüber anderen Einträgen, nicht
gegenüber dem umkonfigurierten Eintrag selbst. Kein Sicherheitsproblem, aber eine mögliche
Doppelkonfiguration.

**Empfehlung:** Beim Reconfigure die `unique_id` auf den neuen Hostnamen aktualisieren, sofern
HA dies im Flow zulässt.

### I-3 – Veraltete Geräte-API (Info, im aktuellen Code behoben)

Ältere Builds nutzten `via_device` und `device_registry.async_get_device`, was HA 2026.11 als
deprecated protokollierte. Der aktuelle Code verwendet `via_device_id` nur, wenn die
HA-Version es unterstützt, und ermittelt Geräte über `async_get_device_by_identifier`. In den
Logs nach dem letzten Deployment traten keine entsprechenden Warnungen mehr auf.

### I-4 – Dienste erst nach erfolgreichem Setup (Info, offen)

Die Dienste werden am Ende von `async_setup_entry` registriert. Schlägt die Einrichtung fehl
(z. B. weil der KeyHelp-Server nicht erreichbar ist), existieren sie bis zum ersten
erfolgreichen Setup nicht; Aufrufe scheitern dann mit „Service not found“. Nach dem ersten
erfolgreichen Setup bleiben sie registriert, auch wenn der Eintrag später entladen wird.

**Empfehlung:** Registrierung in `async_setup(hass, config)` verschieben, damit die Dienste
unabhängig vom Zustand des Eintrags verfügbar sind.

---

## 4. Live-Erprobung (Ende-zu-Ende)

Getestet mit einem temporären KeyHelp-Eintrag gegen einen lokalen Mock-Server mit einem
Kundenkonto und 13 Kunden-Entitäten. Der reale Eintrag `root.skriptfactory.de` blieb
unangetastet (keine Optionsänderung, keine Verlaufslöschung, keine Entity-Umbenennung).

| Szenario | Ergebnis |
| --- | --- |
| Kundenüberwachung aus, Verlauf behalten | Abfrage `delete_history`; 13 Entity-IDs gespeichert; Kundengerät und -entitäten entfernt; Server-Entitäten unverändert |
| Wieder einschalten, Verlauf fortsetzen | Abfrage `continue_history`; exakt dieselben 13 Entity-IDs wiederhergestellt |
| Kundenüberwachung aus, Verlauf löschen | Abfrage bestätigt; Zustände 39 → 0, Statistik und `statistics_meta` 11 → 0; Löschliste 13; beim erneuten Einschalten keine Fortsetzen-Abfrage |
| Verlauf behalten, nicht fortsetzen | 13 neue Entity-IDs mit Suffix `_2`; `unique_id`s unverändert; Generation 2; Reload idempotent (kein `_2_2`) |
| Aufräumen | Temporärer Eintrag gelöscht; 0 Geräte/Entitäten/Zustände; Mock-Server beendet |

Zusätzlich: vollständige Testsuite **46 Tests grün**, `ha core check` ohne Beanstandung,
deployte Dateien (17/17) hashgleich mit Commit `56ebc83`.

---

## 5. Feststellung zum echten KeyHelp-Server

Während der Abschlussprüfung war `root.skriptfactory.de` über HTTPS nicht erreichbar:

```text
IPv4 45.84.197.207, IPv6 2a14:7c0:7000:c00:1337::1
https://.../api/v2/server  → Timeout nach 10 s (IPv4), Verbindung abgelehnt (IPv6)
http://.../                → HTTP 302
```

Der Eintrag wechselt daher zwischen `setup_in_progress` und `setup_retry`; das ist das
erwartete Verhalten der Integration
und **keine Regression** durch diesen Commit. Sobald der Server wieder TLS auf Port 443
anbietet, lädt der Eintrag ohne Eingriff wieder. Die Ursache liegt außerhalb der Integration
(Server/Wartung/Firewall) und sollte beim KeyHelp-Betreiber geprüft werden.

---

## 6. Empfehlungen (priorisiert)

1. **KeyHelp-API-Schlüssel** in KeyHelp auf die HA-IP beschränken und nach Testphasen mit
   HTTP oder deaktivierter TLS-Prüfung rotieren.
2. **HTTPS und TLS-Prüfung** beibehalten; `verify_ssl: false` nur bei bekanntem,
   selbstsigniertem Zertifikat und dokumentierter Ausnahme.
3. **Backups und `.storage`** schützen (Dateirechte, verschlüsselte Backups), da der
   API-Schlüssel dort im Klartext liegt.
4. **Pending-Purge-Liste** beim Setup gegen das Kunden-Präfix validieren (Defense in Depth).
5. **Host-URLs mit Benutzerinformationen** (`user:pass@`) ablehnen.
6. **Erst-Refresh** mit kürzerem Timeout versehen, damit der HA-Bootstrap bei einem Ausfall
   nicht bis zu 94 s wartet.
7. **Reconfigure** die `unique_id` aktualisieren.
8. **Dokumentation**: Diagnose enthält personenbezogene Daten; Login-URLs sind sensibel.
9. **Dienste** in `async_setup` registrieren, damit sie auch bei einem Ausfall des Servers
   vorhanden sind.

---

## 7. Prüfnachweis

- Commits: `56ebc83` (Dienste Admin-only, Hinweise, Diagnose-Test), `0655006`
  (Zustandsreste nach Löschung), `cef2c6c` (Verlaufsabfragen)
- Tests: `pytest -q` → 46 passed (u. a. Verlaufslogik, Generationen, Dienste, Diagnose)
- Live: HA 2026.11.3, Deployed Build hashgleich mit `56ebc83`, `ha core check` ok
- Backups des vorherigen Builds: `/root/keyhelp-backup/keyhelp-20261129224723` (und ältere)
- Der temporäre Live-Eintrag wurde vollständig entfernt; der produktive Eintrag blieb
  unverändert.

**Einschränkung:** Dieses Audit bewertet die Integration, nicht den KeyHelp-Server, die
HA-Installation oder das Netzwerk. Es ersetzt keinen Penetrationstest.
