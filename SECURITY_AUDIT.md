# Sicherheitsaudit – KeyHelp-Integration für Home Assistant

**Version:** 0.1.0 · **Commit:** `e951e35` (Nachbesserung) · **Datum:** 29.11.2026

**Prüfgegenstand:** `custom_components/keyhelp` (API-Client, Config-/Options-Flow, Koordinatoren,
Entitäten, Dienste, Diagnose, Verlaufslöschung) sowie die Einbindung in Home Assistant.

**Prüfumgebung:**

- Lokal: Home Assistant 2026.2.3, Python 3.13.18, pytest 53 Tests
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
M-3 wurde bereits in `56ebc83` behoben. Im Rahmen der Nachbesserung `e951e35` wurden zusätzlich
alle umsetzbaren niedrigen Empfehlungen (N-1, N-3, N-6, I-1, I-2, I-4) behoben; M-2 wurde durch
Standardwerte, Formularhinweise und eine Startwarnung entschärft. M-1, N-2, N-4 und N-5 bleiben
bewusst akzeptierte Restrisiken und sind dokumentiert.

| ID | Befund | Schwere | Status |
| --- | --- | --- | --- |
| M-1 | API-Schlüssel im Klartext in `.storage` und in HA-Backups | Mittel | akzeptiert (HA-Standard), dokumentiert |
| M-2 | TLS-Prüfung abschaltbar, `http://` erlaubt | Mittel | entschärft: Standard HTTPS, Formularhinweis, Startwarnung |
| M-3 | Dienste waren für jeden HA-Benutzer aufrufbar | Mittel | **behoben** in `56ebc83` |
| N-1 | Interne Löschliste wird beim Setup ungeprüft an den Recorder gegeben | Niedrig | **behoben** in `e951e35` |
| N-2 | Frei wählbarer Host (SSRF-Fläche) | Niedrig | akzeptiert (nur Admin) |
| N-3 | Zugangsdaten in der Host-URL werden nicht abgewiesen | Niedrig | **behoben** in `e951e35` |
| N-4 | Diagnose enthält personenbezogene Kundendaten | Niedrig | akzeptiert (Support-Artefakt, dokumentiert) |
| N-5 | Login-URL ist ein sensibles Trägertoken | Niedrig | akzeptiert (Admin-only, kein Logging, dokumentiert) |
| N-6 | Setup blockiert bei unerreichbarem Host bis zu ca. 94 s | Niedrig | **behoben** in `e951e35` |
| I-1 | Wiederholungen auch bei PUT/DELETE/POST | Info | **behoben** in `e951e35` |
| I-2 | `unique_id` bleibt beim Umkonfigurieren auf dem alten Host | Info | **behoben** in `e951e35` (Duplikatschutz über aktuellen Host) |
| I-3 | Veraltete `via_device`-API in älteren Builds | Info | im aktuellen Code behoben |
| I-4 | Dienste werden erst nach erfolgreichem Eintrags-Setup registriert | Info | **behoben** in `e951e35` |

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
  eine bewusste Benutzerentscheidung und wird im Formular sowie beim Start gewarnt.
- **Wiederholungen nur für idempotente Methoden:** GET, HEAD, PUT und DELETE werden bei
  Verbindungsfehlern und 5xx erneut versucht, POST nie. Ein Neustart kann dadurch nicht doppelt
  ausgelöst werden.
- **Löschliste wird gegen die Registry geprüft:** Beim Setup werden nur Entity-IDs gelöscht, die
  noch das Kunden-Präfix dieses Eintrags tragen; manipulierte Fremd-IDs laufen ins Leere.
- **Zugangsdaten in der Host-URL werden abgewiesen:** `user:pass@host` führt zu `invalid_host`.
- **Dienste sind unabhängig vom Eintrags-Setup registriert:** Sie existieren auch, wenn der
  KeyHelp-Server beim Start nicht erreichbar ist.

---

## 3. Befunde

### M-1 – API-Schlüssel im Klartext gespeichert (Mittel, akzeptiert)

Der Schlüssel steht in `entry.data` und damit im Klartext in `.storage/core.config_entries`.
Das entspricht dem HA-Standard für Integrationsdaten. Jeder mit Lese- oder Backup-Zugriff auf
das HA-Dateisystem kann den Schlüssel lesen; HA-Backups enthalten ihn ebenfalls.

**Empfehlung:** KeyHelp-API-Schlüssel in KeyHelp auf die IP-Adresse von Home Assistant
beschränken, bei Verdacht rotieren und HA-Backups verschlüsselt und zugriffsgeschützt lagern.

### M-2 – TLS-Prüfung abschaltbar, HTTP erlaubt (Mittel, entschärft)

`verify_ssl: false` setzt `ssl=False` im aiohttp-Client; Zertifikats- und Hostnamenprüfung
entfallen dann vollständig. `normalize_base_url` akzeptiert außerdem `http://`, wodurch der
API-Schlüssel unverschlüsselt übertragen wird. Beides erfordert eine bewusste
Administratorentscheidung bei der Einrichtung; der Standard ist sicher (HTTPS, Prüfung an).

**Entschärfung:** Das Feld `verify_ssl` trägt in beiden Sprachen einen Formularhinweis, und
beim Setup wird für `http://` bzw. deaktivierte Prüfung eine Warnung ins HA-Log geschrieben.
Der README-Hinweis wurde ergänzt.

**Restrisiko:** Ein Administrator kann HTTP oder `verify_ssl: false` weiterhin bewusst
aktivieren. Das ist für ein Selfhosting-Produkt mit selbstsignierten Zertifikaten notwendig;
Empfehlung bleibt HTTPS mit aktiver Prüfung und Schlüsselrotation nach einer HTTP-Phase.

### M-3 – Dienste ohne Admin-Prüfung (Mittel, behoben)

Die Dienste `reboot_server`, `unban_ip`, `create_login_url` und `set_client_suspended` waren
normale HA-Dienste. Damit konnte **jeder HA-Benutzer**, der Dienste aufrufen darf, den Server
neu starten, IP-Sperren aufheben, Kundenkonten sperren und Anmelde-URLs erzeugen. Das ist eine
Rechteausweitung gegenüber der sonst üblichen Admin-Beschränkung vergleichbarer Dienste.

**Behebung:** Registrierung über `async_register_admin_service`; Aufrufe ohne Benutzerkontext
(z. B. Automationen, Skripte, interne Aufrufe) bleiben erlaubt, direkte Aufrufe durch
Nicht-Administratoren werden mit `Unauthorized` abgewiesen. Test:
`tests/test_services.py::test_services_require_admin`.

### N-1 – Ungeprüfte Löschliste beim Setup (Niedrig, behoben)

Beim Setup ohne Kundenüberwachung wurden die Entity-IDs aus der internen Option
`client_pending_purge_ids` an `recorder.purge_entities` und `async_clear_statistics`
übergeben. Die Liste wurde nur auf `str` geprüft, nicht gegen ein Kunden-Präfix oder die
Registry. Wer die Option über die Admin-API oder `.storage` manipuliert, konnte damit beliebige
Entity-Historien löschen. Da der Recorder seine Löschdienste selbst nur Administratoren
anbietet, entstand dadurch keine zusätzliche Berechtigung – nur ein zusätzlicher Weg für
Administratoren.

**Behebung:** Beim Setup werden die gespeicherten IDs mit den Entity-IDs abgeglichen, die im
Registry noch das Kunden-Präfix dieses Eintrags tragen (`async_client_entity_ids`). Nur diese
Schnittmenge geht an den Recorder, fremde IDs werden ignoriert. Da die Geräte und Entitäten erst
nach dieser Prüfung entfernt werden, funktioniert der normale Löschpfad unverändert. Test:
`tests/test_init.py::test_pending_purge_ignores_foreign_entity_ids`.

**Restrisiko:** Wer die Option manipuliert, kann weiterhin die Historien der zum Eintrag
gehörenden Kunden-Entitäten löschen – genau dafür ist die Option vorgesehen. Beliebige fremde
Entitäten sind nicht mehr erreichbar.

### N-2 – Frei wählbarer Host / SSRF-Fläche (Niedrig, akzeptiert)

Der Host ist frei wählbar, inklusive interner Adressen und beliebiger Ports. Die Integration
sendet den API-Schlüssel dorthin und stellt die Antwort als Sensoren bereit. Das ist nur durch
Administratoren konfigurierbar und für ein Selfhosting-Produkt beabsichtigt.

**Empfehlung:** In der Dokumentation darauf hinweisen, dass nur vertrauenswürdige Ziele
eingetragen werden; keine technische Einschränkung, weil KeyHelp typischerweise intern läuft.

### N-3 – Zugangsdaten in der Host-URL (Niedrig, behoben)

`normalize_base_url` übernahm den `netloc` unverändert. Eine Eingabe wie
`https://benutzer:passwort@panel.example.com` hätte die Zugangsdaten in `entry.data.host`
gespeichert; die Diagnose redigiert nur Schlüssel aus `SECRET_KEYS`, `host` ist keiner davon.
Das Szenario setzt eine ungewöhnliche Eingabe durch einen Administrator voraus.

**Behebung:** `normalize_base_url` weist URLs mit `username` oder `password` jetzt mit
`ValueError` ab. Der Config- und der Reconfigure-Flow quittieren das mit `invalid_host`.
Tests: `tests/test_api.py::test_normalize_base_url_invalid`,
`tests/test_config_flow.py::test_user_flow_rejects_credentials_in_host`.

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

### N-6 – Langsamer Setup bei unerreichbarem Host (Niedrig, behoben)

Der Client verwendete 30 s Timeout und bis zu drei Versuche (Verzögerungen 1 s und 3 s). Bei
einem nicht erreichbaren Host blockierte der erste Refresh daher bis zu ca. 94 s; der
HA-Bootstrap wartete entsprechend (im Live-Test beobachtet). Das ist ein
Verfügbarkeits-, kein Vertraulichkeitsproblem.

**Behebung:** Während des Eintrags-Setups verwendet der Client einen eigenen Timeout von 15 s
und sendet keine Wiederholungen. Der Bootstrap wartet damit im Regelfall höchstens 15 s, bei
nacheinander fehlschlagenden Server-, Kunden- und Ops-Abfragen höchstens ca. 45 s. Nach
erfolgreichem Setup gelten wieder die regulären 30 s mit Retries für die Polls. Der
Config-Flow (Verbindungstest) behält bewusst die längeren Retries, damit ein kurzer
Webserver-Reload nicht fälschlich als „nicht erreichbar“ gemeldet wird.

### I-1 – Wiederholungen bei allen Methoden (Info, behoben)

`_request` wiederholte bei Verbindungsfehlern/Timeouts und bei 500/502/503/504 unabhängig von
der HTTP-Methode. POST (Reboot) hätte dadurch doppelt ausgelöst werden können; PUT (Kunde
aktualisieren) und DELETE (IP entsperren) sind idempotent. Im Live-Test wurden keine
Doppelwirkungen beobachtet.

**Behebung:** Wiederholt werden nur noch GET, HEAD, PUT und DELETE. Ein POST wird genau einmal
gesendet, auch bei Timeout oder 5xx. Test:
`tests/test_api.py::test_post_is_not_retried_on_server_error`.

### I-2 – `unique_id` beim Umkonfigurieren (Info, behoben)

Beim Reconfigure-Flow bleibt die `unique_id` des Eintrags der alte Hostname. Der
Duplikatschutz griff dadurch für den neuen Host nur gegenüber anderen Einträgen, nicht
gegenüber dem umkonfigurierten Eintrag selbst. Kein Sicherheitsproblem, aber eine mögliche
Doppelkonfiguration.

**Behebung:** Die `unique_id` bleibt absichtlich unverändert, weil Home Assistant das Ändern
einer bestehenden `unique_id` als veraltet markiert. Stattdessen prüft `_host_is_configured`
bei Neuanlage und Reconfigure sowohl die `unique_id` als auch den aktuell in `entry.data.host`
hinterlegten Host aller anderen Einträge. Damit kann weder für den alten noch für den neuen
Host ein zweiter Eintrag entstehen. Test:
`tests/test_config_flow.py::test_reconfigure_rejects_duplicate_host`.

### I-3 – Veraltete Geräte-API (Info, im aktuellen Code behoben)

Ältere Builds nutzten `via_device` und `device_registry.async_get_device`, was HA 2026.11 als
deprecated protokollierte. Der aktuelle Code verwendet `via_device_id` nur, wenn die
HA-Version es unterstützt, und ermittelt Geräte über `async_get_device_by_identifier`. In den
Logs nach dem letzten Deployment traten keine entsprechenden Warnungen mehr auf.

### I-4 – Dienste erst nach erfolgreichem Setup (Info, behoben)

Die Dienste wurden am Ende von `async_setup_entry` registriert. Schlug die Einrichtung fehl
(z. B. weil der KeyHelp-Server nicht erreichbar ist), existierten sie bis zum ersten
erfolgreichen Setup nicht; Aufrufe scheiterten dann mit „Service not found“. Nach dem ersten
erfolgreichen Setup blieben sie registriert, auch wenn der Eintrag später entladen wurde.

**Behebung:** Die Dienste werden jetzt in `async_setup(hass, config)` registriert, zusätzlich
idempotent am Ende von `async_setup_entry`. Damit sind sie auch während eines fehlgeschlagenen
oder im Retry stehenden Eintrags-Setups vorhanden; `_resolve_entry` weist Aufrufe ohne
geladenen Eintrag weiterhin mit einer klaren Fehlermeldung ab. Test:
`tests/test_services.py::test_services_register_without_config_entry`.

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

Zusätzlich: vollständige Testsuite **53 Tests grün**, `ha core check` ohne Beanstandung,
deployte Dateien (17/17) hashgleich mit Commit `e951e35`. Nach dem Neustart waren die vier
KeyHelp-Dienste über die REST-API sichtbar, obwohl der reale Eintrag wegen der externen
Nichterreichbarkeit im Zustand `setup_retry` stand – I-4 ist damit auch live bestätigt.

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

Die Punkte 4–9 der ursprünglichen Empfehlungsliste sind mit `e951e35` umgesetzt
(N-1, N-3, N-6, I-2, I-4 sowie die Dokumentation); I-1 wurde zusätzlich behoben. Es verbleiben
bewusst akzeptierte Restrisiken:

1. **KeyHelp-API-Schlüssel** in KeyHelp auf die HA-IP beschränken und nach Testphasen mit
   HTTP oder deaktivierter TLS-Prüfung rotieren.
2. **HTTPS und TLS-Prüfung** beibehalten; `verify_ssl: false` nur bei bekanntem,
   selbstsigniertem Zertifikat und dokumentierter Ausnahme.
3. **Backups und `.storage`** schützen (Dateirechte, verschlüsselte Backups), da der
   API-Schlüssel dort im Klartext liegt.
4. **Dokumentation**: Diagnose enthält personenbezogene Daten; Login-URLs sind sensible
   Trägertokens. Beides ist im README und hier beschrieben.
5. **Nur vertrauenswürdige Hosts** eintragen (N-2); die Integration sendet den API-Schlüssel an
   den konfigurierten Host.

---

## 7. Prüfnachweis

- Commits: `e951e35` (Nachbesserung der Sicherheitsbefunde), `41f82a6` (Audit und
  Sicherheitshinweise), `56ebc83` (Dienste Admin-only, Hinweise, Diagnose-Test), `0655006`
  (Zustandsreste nach Löschung), `cef2c6c` (Verlaufsabfragen)
- Tests: `pytest -q` → 53 passed (u. a. Verlaufslogik, Generationen, Dienste, Diagnose,
  Retry-Verhalten, Host-Validierung, Duplikatschutz)
- Live: HA 2026.11.3, Deployed Build hashgleich mit `e951e35` (17/17 Dateien), `ha core check` ok,
  KeyHelp-Dienste trotz `setup_retry` des realen Eintrags registriert
- Backups des vorherigen Builds: `/root/keyhelp-backup/keyhelp-20261129224723` (und ältere)
- Der temporäre Live-Eintrag wurde vollständig entfernt; der produktive Eintrag blieb
  unverändert.

**Einschränkung:** Dieses Audit bewertet die Integration, nicht den KeyHelp-Server, die
HA-Installation oder das Netzwerk. Es ersetzt keinen Penetrationstest.
