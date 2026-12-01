# Sicherheitsaudit – KeyHelp-Integration für Home Assistant

**Stand:** 1. Dezember 2026  
**Geprüfter Code:** `2916359` auf `main` (Version 0.1.0; Sicherheitsnachbesserung auf Basis `e951e35`)  
**Prüfgegenstand:** `custom_components/keyhelp` vollständig: API-Client, Config- und Options-Flow,
Koordinatoren, Sensoren, Dienste, Registry-/Verlaufslogik, Diagnose sowie Manifest und
Übersetzungen.  
**Prüfumgebung:** Home Assistant 2026.11.3 (Supervised, Produktivsystem) und lokal
Home Assistant 2026.2.3 mit Python 3.13.18.  
**Art der Prüfung:** Quellcode- und Konfigurationsanalyse, automatisierte Tests,
Dependency-Prüfung und manuelle Secret-Prüfung, read-only Live-Prüfung. Kein Penetrationstest, kein Audit des KeyHelp-Servers,
der Home-Assistant-Installation oder des Netzwerks.

> **Produktivschutz:** Während dieser Prüfung wurden am Live-System ausschließlich lesende
> Aktionen ausgeführt (HTTP GET, Log- und Hash-Prüfung, `ha core check`). Es gab keinen
> KeyHelp-Neustart, keine Löschung, keine Optionsänderung und keine Änderung an Entitäten.
> Dieses Dokument ersetzt das vorherige Audit vollständig.

---

## 1. Ergebnis auf einen Blick

Die Integration enthält **keine kritischen oder hohen Schwachstellen**. Sie hat keine externen
Python-Abhängigkeiten, führt keinen Code aus fremden Daten aus, protokolliert den API-Schlüssel
nicht und redigiert bekannte Secrets in der Diagnose. Die zwei mittleren Risiken betreffen den
API-Schlüssel im Ruhezustand und die bewusst abschaltbare TLS-Prüfung; beide sind für ein
Selfhosting-Produkt dokumentiert und nur durch Administratoren beeinflussbar.

Gegenüber dem alten Audit wurden drei konkrete Befunde neu aufgenommen und in `2916359`
behoben: Der gespeicherte API-Schlüssel wurde im Reconfigure-Formular vorausgefüllt und in
allen Formularen unmaskiert angezeigt (N-1), der `X-API-Key`-Header wurde bei einem
Cross-Origin-Redirect weitergegeben (N-6), und eine fehlgeschlagene Verlaufslöschung wurde
dem Benutzer nicht gemeldet (N-8). Die englischen Übersetzungen (F-1) wurden ebenfalls
vervollständigt. Offen bleiben die funktionalen Randbefunde F-2 bis F-4; keiner davon
ermöglicht einem Nicht-Administrator den Zugriff auf den KeyHelp-Server.

**Nachbesserung `2916359`:** N-1, N-6, N-8 und F-1 sind behoben und durch neue Tests
abgedeckt; die Testsuite umfasst jetzt 58 Tests. F-2 bis F-4 bleiben offen.

### Sicherheitsbefunde

| ID | Befund | Schwere | Status |
| --- | --- | --- | --- |
| M-1 | API-Schlüssel im Klartext in `.storage` und in HA-Backups | Mittel | akzeptiert (HA-Standard), dokumentiert |
| M-2 | TLS-Prüfung abschaltbar, `http://` erlaubt | Mittel | entschärft: Standard HTTPS, Warnungen; Restrisiko |
| N-1 | API-Schlüssel wird im Reconfigure-Formular vorausgefüllt und unmaskiert angezeigt | Niedrig | **behoben** in `2916359` |
| N-2 | Frei wählbarer Host einschließlich interner Ziele (SSRF-Fläche) | Niedrig | akzeptiert (nur Admin) |
| N-3 | Diagnose und IP-Attribute enthalten personenbezogene/operative Daten | Niedrig | akzeptiert (Support-Artefakt) |
| N-4 | Login-URL ist ein sensibles Trägertoken | Niedrig | akzeptiert (Admin-only, kein Logging) |
| N-5 | Reboot-Dienst ist destruktiv; Automationen umgehen die Admin-Prüfung | Niedrig | dokumentiert, akzeptiert |
| N-6 | `X-API-Key` wird bei Cross-Origin-Redirects weitergegeben | Niedrig | **behoben** in `2916359` |
| N-7 | Antwortgröße ist nicht begrenzt (Speicher-DoS bei kompromittiertem Server) | Niedrig | akzeptiert (vertrauenswürdiger Peer) |
| N-8 | Fehlgeschlagene Verlaufslöschung wird nur geloggt, nicht gemeldet | Niedrig | **behoben** in `2916359` |
| I-1 | DELETE wird wiederholt; nach verlorener Antwort kann ein falscher 404-Fehler entstehen | Info | akzeptiert |

### Funktionale Randbefunde aus der Fehlerprüfung

| ID | Befund | Auswirkung | Status |
| --- | --- | --- | --- |
| F-1 | `translations/en.json` ist unvollständig (8 Schlüssel fehlen) | Englische UI zeigt Sicherheitshinweis und Verlaufsdialoge nicht | **behoben** in `2916359` |
| F-2 | Explizit angegebener, nicht geladener `config_entry` führt zu `AttributeError` | Dienste werfen einen unklaren Fehler statt `ServiceValidationError` | offen |
| F-3 | Verbindungstest im Config-Flow kann ca. 94 s blockieren | Langsame Einrichtung/Reauth bei unerreichbarem Host | offen, nicht sicherheitskritisch |
| F-4 | Ungültige Header-Zeichen im API-Schlüssel werden nicht abgefangen | Config-Flow endet mit unerwartetem Fehler | offen, gering |

---

## 2. Positiv festgestellt

- **Keine externen Laufzeitabhängigkeiten:** `manifest.json` deklariert `requirements: []`.
  Verwendet werden ausschließlich Home-Assistant-Bordmittel und das von HA bereitgestellte
  `aiohttp`.
- **Keine gefährlichen Senken:** kein `eval`, `exec`, `subprocess`, kein Datei- oder
  Shell-Zugriff. Die Integration spricht ausschließlich HTTP/JSON mit dem konfigurierten Host.
- **API-Schlüssel nur im Header:** `X-API-Key` wird ausschließlich in `_headers` gesetzt. In
  keiner Logmeldung, keinem Sensor und keiner Diagnose erscheint der Schlüssel im Klartext.
- **Diagnose redigiert bekannte Secrets:** `SECRET_KEYS` deckt `api_key`, `password`,
  `password_hash`, `password_hash_os` und `private_key` ab; die Redaktion ist rekursiv und
  durch `tests/test_diagnostics.py` abgesichert.
- **Dienste sind Administratoren vorbehalten:** Registrierung über
  `async_register_admin_service`; Nicht-Administratoren erhalten `Unauthorized`. Test:
  `tests/test_services.py::test_services_require_admin`.
- **Dienste existieren unabhängig vom Eintrags-Setup:** Registrierung bereits in
  `async_setup()`; live bestätigt, als der Eintrag während der externen Störung im
  `setup_retry` stand.
- **TLS ist standardmäßig aktiv** (`DEFAULT_VERIFY_SSL = True`); die Deaktivierung ist eine
  bewusste Administratorentscheidung und erzeugt eine Startwarnung.
- **Zugangsdaten in der Host-URL werden abgewiesen:** `user:pass@host` führt zu
  `invalid_host` (`normalize_base_url`), nicht zu einer stillen Speicherung in `entry.data`.
- **Kein POST-Retry:** Neustarts werden genau einmal gesendet, auch bei Timeout oder 5xx.
  Test: `tests/test_api.py::test_post_is_not_retried_on_server_error`.
- **Kurzer Erst-Refresh:** 15 s Timeout und keine Retries während des Setups verhindern ein
  minutenlanges Blockieren des HA-Bootstraps bei unerreichbarem Server.
- **Destruktive Verlaufslöschung ist abgesichert:** ausdrückliche Bestätigung, Standard
  „nicht löschen“, nur zuvor ermittelte Kunden-Entitäten, und die gespeicherte Löschliste wird
  beim Setup gegen die Entity-Registry dieses Eintrags geschnitten.
- **Keine Secrets im Repository:** Die manuelle Prüfung fand nur den Header-Namen
  `X-API-Key` und Test-/Dokumentationsplatzhalter, keine echten Schlüssel oder Passwörter.

---

## 3. Sicherheitsbefunde im Detail

### M-1 – API-Schlüssel im Klartext gespeichert (Mittel, akzeptiert)

Der Schlüssel steht als `entry.data["api_key"]` im Klartext in
`.storage/core.config_entries`. Damit ist er für jeden mit Lesezugriff auf das
Home-Assistant-Dateisystem sowie in HA-Backups lesbar. Das ist das Standardverhalten von
Home-Assistant-Integrationen und kein Fehler dieser Integration, aber ein reales
Vertraulichkeitsrisiko.

**Empfehlung:** In KeyHelp die IP-Adresse von Home Assistant für den Schlüssel zulassen, den
Schlüssel bei Verdacht oder nach HTTP-/TLS-Ausnahmen rotieren und Backups verschlüsselt sowie
zugriffsgeschützt lagern. Ein Wechsel auf einen HA-Secret-Store ist mit dem Config-Entry-Modell
nicht ohne Weiteres möglich und wäre eine Architekturentscheidung.

### M-2 – TLS-Prüfung abschaltbar, HTTP erlaubt (Mittel, entschärft)

`verify_ssl: false` setzt im aiohttp-Request `ssl=False`; Zertifikats- und Hostnamenprüfung
entfallen. `normalize_base_url` akzeptiert außerdem `http://`, wodurch der API-Schlüssel
unverschlüsselt übertragen wird. Beides erfordert eine bewusste Entscheidung eines
Administrators; Standard sind HTTPS und aktive Prüfung.

**Entschärfung:** Der Start warnt bei `http://` und bei deaktivierter Prüfung
(`__init__.py:95-103`), der Formularhinweis ist in `strings.json`, Deutsch und Englisch
vorhanden, und der README-Abschnitt „Sicherheit“ weist darauf hin; die Startwarnung ist
sprachunabhängig.

**Restrisiko:** Ein Administrator kann die Prüfung weiterhin absichtlich abschalten. Das ist
für selbstsignierte Zertifikate in einem vertrauenswürdigen Netz sinnvoll, bleibt aber ein
MITM-Risiko. Empfehlung: HTTPS mit aktiver Prüfung beibehalten und nach einer HTTP-Phase den
Schlüssel rotieren.

### N-1 – API-Schlüssel im Reconfigure-Formular vorausgefüllt und unmaskiert (Niedrig, behoben)

Bis `e951e35` setzte `_user_schema()` bei vorhandenen Defaults den gespeicherten API-Schlüssel
als Formular-Default. `async_step_reconfigure` übergab `entry.data`, sodass der **gespeicherte
Schlüssel an den Browser** übertragen und im Formular angezeigt wurde. Das Feld war in allen
Flows als einfacher `str` definiert, nicht als Passwortfeld; der Schlüssel war damit auch beim
Tippen und bei Bildschirmfreigaben sichtbar.

**Auswirkung:** Die Vorausfüllung war unnötig und erweiterte die Angriffsfläche auf
Browser-Erweiterungen, XSS in Drittkarten, Bildschirmaufnahmen und versehentliche Übermittlung
an einen falsch eingetragenen Host. Das setzt Admin-Zugriff oder eine kompromittierte
Admin-Sitzung voraus und war deshalb „Niedrig“, aber vermeidbar.

**Behoben in `2916359`:** Alle API-Key-Felder (Ersteinrichtung, Reauth, Reconfigure) verwenden
`TextSelector(type=PASSWORD)`. Der gespeicherte Schlüssel wird nie als Default an den Browser
gegeben; beim Reconfigure ist das Feld optional und ein leeres Feld behält den vorhandenen
Schlüssel. Ein Hinweis im Formular erklärt das. Tests prüfen Maskierung, fehlende Vorausfüllung
und die Beibehaltung des Schlüssels.

### N-2 – Frei wählbarer Host / SSRF-Fläche (Niedrig, akzeptiert)

Der Host ist frei wählbar, inklusive `localhost`, interner Netze, beliebiger Ports und Pfade.
Die Integration sendet den API-Schlüssel an dieses Ziel und stellt die Antwort als Sensoren
bereit. Nur Administratoren können den Eintrag anlegen oder ändern; für ein Selfhosting-
Produkt ist die freie Zielwahl beabsichtigt.

**Empfehlung:** Nur vertrauenswürdige Ziele eintragen und die Administration von Home
Assistant auf vertrauenswürdige Personen beschränken. Eine technische Beschränkung auf
öffentliche IPs wäre für KeyHelp-Installationen im LAN unbrauchbar.

### N-3 – Personenbezogene und operative Daten in Diagnose/Attributen (Niedrig, akzeptiert)

Die Diagnose enthält Kundenstammdaten, Statistiken und Traffic (`diagnostics.py:24-43`).
Redigiert werden nur Schlüssel aus `SECRET_KEYS`; Namen, Benutzernamen, E-Mail-Adressen,
Domains und IP-Adressen bleiben sichtbar. Zusätzlich stellt der Fail2ban-Sensor die Liste der
gesperrten IPs als Zustandsattribut bereit (`sensor.py`); authentifizierte HA-Benutzer können
diese Attribute je nach Berechtigungsmodell einsehen.

Die HA-Diagnose-Endpunkte sind admin-only (`@websocket_api.require_admin`), der
Diagnose-Download ist also kein allgemeiner Benutzerzugriff. Für den Support ist die Datei
dennoch sensibel.

**Empfehlung:** Diagnosedateien nur mit passendem Empfängerkreis teilen, vor Weitergabe
Kundennamen/IPs entfernen und die IP-Liste nicht in breit sichtbaren Dashboards verwenden.

### N-4 – Login-URL als sensibles Trägertoken (Niedrig, akzeptiert)

`create_login_url` liefert eine 60 Minuten gültige Anmelde-URL zurück (`services.py:125-135`).
Die Integration protokolliert sie nicht; sie kann aber in Automationen, Skript-Traces,
Benachrichtigungen oder Dashboards landen. Der Dienst ist Administratoren vorbehalten.

**Empfehlung:** URL nicht persistieren, nicht in breiten Benachrichtigungskanälen verwenden
und die Gültigkeitsdauer in KeyHelp kurz halten.

### N-5 – Destruktiver Reboot-Dienst und Automationen (Niedrig, dokumentiert)

`reboot_server` startet den KeyHelp-Server nach vier Sekunden neu (`services.py:104-111`).
Die Registrierung über `async_register_admin_service` schützt vor direkten Aufrufen durch
Nicht-Administratoren. Home Assistant lässt Aufrufe **ohne Benutzerkontext** (Automationen,
Skripte, interne Aufrufe) jedoch bewusst durch; das ist in `README.md:93-94` dokumentiert.

**Auswirkung:** Ein Administrator kann eine Automation bauen, die den Server neu startet;
wer diese Automation auslösen darf, kann indirekt neu starten. Das ist eine operative, keine
klassische Rechteausweitung. Ein fehlerhafter Aufruf kann die Produktion unterbrechen.

**Empfehlung:** Reboot nur in bewusst erstellten Skripten mit Bestätigung verwenden, nicht
in Dashboards oder für Nicht-Administratoren auslösbare Automationen einbinden. Langfristig
wäre ein zusätzliches `confirm: true`-Feld im Schema eine sinnvolle Schutzschicht; das würde
bestehende Automationen brechen und ist daher eine Produktentscheidung.

### N-6 – `X-API-Key` bei Cross-Origin-Redirects (Niedrig, behoben)

Bis `e951e35` folgte der API-Client Redirects mit den aiohttp-Standardeinstellungen. aiohttp
entfernt bei einem Wechsel des Origins nur den `Authorization`-Header; eigene Header wie
`X-API-Key` blieben erhalten. Antwortete der KeyHelp-Server oder ein vorgelagerter Proxy mit
einem Redirect auf einen anderen Host, wurde der API-Schlüssel dorthin mitgesendet.

**Auswirkung:** Der reguläre KeyHelp-Server besitzt den Schlüssel ohnehin. Das Risiko
entstand durch einen kompromittierten oder fehlkonfigurierten Webserver/Proxy, der auf ein
fremdes Ziel umleitet, sowie bei abgeschalteter TLS-Prüfung durch einen MITM. Die
Wahrscheinlichkeit war gering, die Vermeidung aber einfach.

**Behoben in `2916359`:** Der Client setzt `allow_redirects=False`; jede 3xx-Antwort wird als
`KeyHelpApiError` mit klarer Meldung behandelt, es wird kein Redirect-Ziel kontaktiert. Ein Test
mit einem 302 auf einen fremden Host prüft, dass die Ziel-URL nicht aufgerufen wird. Die
Dokumentation weist darauf hin, dass Weiterleitungen nicht verfolgt werden.

### N-7 – Unbegrenzte Antwortgröße (Niedrig, akzeptiert)

`_send` liest die komplette Antwort mit `response.text()` in den Speicher und parst sie
anschließend als JSON (`api.py:146-152`). Es gibt keine Obergrenze für die Body-Größe.
Ein kompromittierter oder fehlerhafter KeyHelp-Server könnte damit den HA-Prozess
unnötig belasten. Der Server ist ein explizit vom Administrator konfigurierter,
vertrauenswürdiger Peer.

**Empfehlung:** Bei Bedarf `Content-Length` prüfen oder streamend mit einer Obergrenze lesen.

### N-8 – Fehlgeschlagene Verlaufslöschung wird verschluckt (Niedrig, behoben)

`async_delete_entity_history` fing jede Exception und schrieb nur eine Warnung. Der
Options-Flow meldete dem Benutzer dennoch Erfolg; die Historien konnten also weiterhin
vorhanden sein, obwohl „Verlauf löschen“ bestätigt wurde. Zusätzlich war
`async_clear_statistics` fire-and-forget und wurde nicht auf Fehler geprüft.

**Auswirkung:** Eine Datenschutz-/Erwartungslücke, kein Zugriffsproblem. Wer den Verlauf
löschen wollte, erfuhr nicht, dass die Löschung fehlgeschlagen ist.

**Behoben in `2916359`:** Die Funktion gibt jetzt `True`/`False` zurück. Options-Flow und
Setup erzeugen bei einem Fehler eine Persistent Notification mit stabiler ID und behalten die
ausstehenden Purge-IDs, sodass der nächste Setup-Lauf die Löschung wiederholt. Bei Erfolg wird
die Notification entfernt. Der Test deckt den Fehlerfall und das Beibehalten der ausstehenden
Purge-IDs ab.

### I-1 – Wiederholung von DELETE (Info, akzeptiert)

DELETE ist grundsätzlich idempotent und wird deshalb wie GET/HEAD/PUT wiederholt
(`api.py:18-20`). Geht die erfolgreiche Antwort verloren und der Retry trifft einen bereits
entfernten Datensatz, kann ein 404 als Fehler gemeldet werden, obwohl die Aktion erfolgreich
war. Für `unban_ip` ist das nur eine irreführende Fehlermeldung, keine Doppelwirkung.

**Empfehlung:** Bei Bedarf 404 nach einem Retry als Erfolg behandeln oder DELETE von der
Retry-Liste nehmen.

---

## 4. Funktionale Randbefunde

### F-1 – Englische Übersetzungen unvollständig (behoben)

Der Schlüsselvergleich zwischen `strings.json` und den Laufzeit-Übersetzungen ergab für
`translations/de.json` keine Lücke, für `translations/en.json` jedoch acht fehlende Schlüssel:

- `config.step.user.data_description.verify_ssl`
- `config.step.reconfigure.data_description.verify_ssl`
- `options.step.delete_history.title`, `.description`, `.data.delete_history`
- `options.step.continue_history.title`, `.description`, `.data.continue_history`

Damit fehlte englischsprachigen Installationen der Sicherheitshinweis zur TLS-Prüfung sowie die
Texte der Verlaufsdialoge. Die deutschen Texte waren vollständig.

**Behoben in `2916359`:** `en.json` enthält alle Schlüssel aus `strings.json`, einschließlich des
neuen Hinweises „Leave empty to keep the current API key.“ für das Reconfigure-Formular. Der
neue Test `tests/test_translations.py` vergleicht die Schlüsselmengen von `strings.json`,
`de.json` und `en.json` und verhindert künftige Lücken.

### F-2 – Dienst mit explizitem, nicht geladenem Eintrag (offen)

`_resolve_entry` prüft bei explizit angegebenem `config_entry` nur Domain und Existenz, nicht
den Zustand (`services.py:57-62`). Ein Eintrag im Zustand `setup_retry` hat noch kein
`runtime_data`; der anschließende Zugriff (`services.py:106`, `:115` usw.) führt zu einem
`AttributeError` statt zu einer klaren `ServiceValidationError`.

**Empfehlung:** Bei expliziter Auswahl `entry.state is ConfigEntryState.LOADED` prüfen und
sonst eine verständliche Validierungsfehlermeldung liefern.

### F-3 – Langsamer Verbindungstest im Config-Flow (offen, nicht sicherheitskritisch)

Der Config-/Reauth-/Reconfigure-Test verwendet den normalen Client mit 30 s Timeout und drei
Versuchen. Bei unerreichbarem Host kann ein Formular daher ca. 94 s blockieren
(`config_flow.py:129-155`). Das Setup selbst ist mit 15 s und ohne Retries bereits entschärft;
der Flow behält die längeren Versuche bewusst, damit ein kurzer Webserver-Reload nicht
fälschlich als Ausfall gemeldet wird.

**Empfehlung:** Für den Verbindungstest einen kürzeren Timeout (z. B. 15 s) und höchstens
einen Retry verwenden oder den Test asynchron mit sichtbarem Fortschritt gestalten.

### F-4 – API-Schlüssel mit ungültigen Header-Zeichen (offen, gering)

`_async_validate` fängt `KeyHelpError` und `TimeoutError`, aber keinen `ValueError`, den
aiohttp beim Setzen eines Headers mit ungültigen Zeichen (z. B. Zeilenumbruch) auslösen kann.
Ein solcher Schlüssel führt zu einem unerwarteten Flow-Fehler statt zu `invalid_auth`.

**Empfehlung:** `ValueError` im Validierungspfad abfangen und als `invalid_auth` oder
`unknown` mit klarer Meldung behandeln.

---

## 5. Durchgeführte Prüfungen

| Prüfung | Ergebnis |
| --- | --- |
| Testsuite (`pytest -q`) | **58 passed** in 1,43 s |
| Bytecode-Kompilierung (`compileall`) | ohne Fehler |
| JSON-Validierung (Manifest, `hacs.json`, Strings, Übersetzungen) | 5/5 gültig |
| Übersetzungs-Parität (`strings.json`, `de.json`, `en.json`) | vollständig, per Test abgesichert |
| Abhängigkeiten (`pip check`) | keine gebrochenen Anforderungen |
| Manuelle Secret-Prüfung im Repository | keine echten Schlüssel/Passwörter gefunden |
| Live-API (read-only) | `/api/` HTTP 200 |
| Live-Config-Entry | geladen |
| Live-Entitäten | 40 KeyHelp-Zustände, keine `unavailable` |
| Live-Dienste | `reboot_server`, `unban_ip`, `create_login_url`, `set_client_suspended` vorhanden |
| Deployment | 17/17 Dateien hashgleich mit `e951e35`; Nachbesserung `2916359` **nicht** ausgerollt |
| `ha core check` | „Command completed successfully“ |
| Logs | nach der Wiederherstellung keine neuen KeyHelp-Fehler; ältere Timeout-/503-Meldungen stammen aus der externen Ausfallphase |

Die Live-Prüfung hat den KeyHelp-Server nicht verändert. Der produktive Eintrag, seine
Optionen, Entitäten und Historien wurden nicht angefasst. Der während der Ausfallphase
notwendige Reload des HA-Eintrags liegt vor diesem Audit und betraf nur Home Assistant, nicht
den KeyHelp-Server. Die Nachbesserung `2916359` ist nur im Repository und in der lokalen
Testsuite verifiziert; ein Deployment nach Live ist bewusst nicht erfolgt.

**Grenzen:** Dieses Audit ist eine statische Prüfung plus Test- und Live-Verifikation. Es
enthält keinen Penetrationstest, keine Lasttests und keine Prüfung der KeyHelp-Server-
Konfiguration, der HA-Authentifizierung oder des Netzwerks. Ein kompromittierter
HA-Administrator oder ein kompromittierter KeyHelp-Server liegt außerhalb des Modells.

---

## 6. Empfehlungen (priorisiert)

1. **F-2/F-3/F-4 beheben:** Dienstzustand prüfen, Verbindungstest kürzen, ungültige
   Header-Werte abfangen.
2. **Betrieb:** API-Schlüssel in KeyHelp auf die HA-IP beschränken, HTTPS mit aktiver
   Zertifikatsprüfung verwenden, `.storage` und Backups schützen, Diagnosedateien nur
   zweckgebunden teilen und Reboot-Automationen nicht für Nicht-Administratoren auslösbar
   machen.

Die zuvor empfohlenen Punkte N-1, N-6, N-8 und F-1 sind mit `2916359` umgesetzt und durch
Tests abgedeckt.

Die mittleren Risiken M-1 und M-2 bleiben bewusst akzeptiert: Sie sind für das
Config-Entry-Modell von Home Assistant bzw. für selbstsignierte KeyHelp-Zertifikate
notwendig und durch Dokumentation, IP-Beschränkung und Schlüsselrotation beherrschbar.

---

## 7. Bewertung

Die Integration ist für den Betrieb durch vertrauenswürdige Home-Assistant-Administratoren
geeignet. Es gibt keine kritischen oder hohen Schwachstellen und keine direkte
Rechteausweitung für normale HA-Benutzer. Die verbleibenden Risiken sind überwiegend
Betriebs- und Defense-in-Depth-Themen: Klartextspeicherung des Schlüssels, optionale
TLS-Abschaltung und die Sichtbarkeit personenbezogener Daten. Die zuvor offenen Befunde
N-1, N-6, N-8 und F-1 sind behoben; F-2 bis F-4 bleiben als funktionale Randbefunde offen
und lassen sich ohne Änderung des Produktivservers beheben.

**Prüfnachweis:** Code `2916359`; Testsuite 58/58; Übersetzungs-Parität per Test; Live läuft
weiterhin `e951e35` (17/17 hashgleich), die Nachbesserung wurde nicht ausgerollt; Live-Eintrag
geladen; `ha core check` erfolgreich. Die Prüfung erfolgte read-only am Produktivsystem.
