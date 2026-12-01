![KeyHelp](assets/icon.svg)

# KeyHelp Integration für Home Assistant

Lokale Überwachung eines [KeyHelp](https://www.keyhelp.de)-Servers über die REST-API (v2.15) –
ohne Cloud, ausschließlich im eigenen Netz.

## Funktionen

**Server**

- Laufzeit, Last (1/5/15 Minuten und Prozent), Prozesse, E-Mails in der Warteschlange
- Speicher, Inodes und Swap (belegt, frei, Prozent)
- Zähler: Administratoren, Kunden, Domains, Subdomains, E-Mail-Konten, E-Mail-Adressen,
  E-Mail-Weiterleitungen, Datenbanken, FTP-Benutzer, Cronjobs
- Belegter Speicher und Traffic des laufenden Monats
- Verfügbare Updates und Sicherheitsupdates
- Versionen von KeyHelp, PHP, Datenbank und Kernel (diagnostisch)

**Binärsensoren**: Neustart erforderlich, Betriebssystem veraltet, KeyHelp Pro, API erreichbar

**Kundenkonten** (optional, pro Konto ein Untergerät)

- Status (`okay`, `error`, `config_new`, `config_update`; Statuscode `0` erscheint als
  unbekannt) und Sperre
- Auslastung von Speicherplatz, Dateien, Traffic, Domains, Subdomains, E-Mail-Konten,
  E-Mail-Adressen, E-Mail-Weiterleitungen, Datenbanken, FTP-Benutzern und Cronjobs
  – mit Limit (`max`) und Prozentwert (`percent`) als Attribute, beim Traffic zusätzlich
  die Aufteilung nach HTTP, FTP, POP3, IMAP und SMTP

**Betrieb**

- Status, Fortschritt und Endzeit der letzten Sicherung
- Fehlgeschlagene Sicherungen der letzten 24 Stunden
- Gesperrte IP-Adressen inklusive Liste als Attribut

## Voraussetzungen

- Home Assistant 2024.11 oder neuer (getestet mit 2024.11.3, 2026.2.3 und 2026.11.3)
- KeyHelp-Server mit aktivierter API (v2) und einem API-Schlüssel

> **Begriffe:** Seit Home Assistant 2026.11 heißt HACS **Marketplace**; seit Home Assistant
> 2026.2 heißen Add-ons **Apps**. Die Metadatendatei `hacs.json` behält ihren Namen.

## Installation

### Über den Marketplace (ab Home Assistant 2026.11)

Der Marketplace löst HACS ab und ist bereits in Home Assistant enthalten.

1. **Einstellungen → Marketplace** öffnen.
2. Oben rechts **Add from link** wählen.
3. Die GitHub-URL dieses Repositories als vollständige URL oder als `owner/repository`
   eintragen; falls nötig GitHub verbinden und als Typ **Integration** wählen.
4. Repository öffnen, **KeyHelp** installieren und Home Assistant neu starten.

> Der Marketplace akzeptiert nur **öffentliche** GitHub-Repositories und verwendet
> weiterhin die Metadatendatei `hacs.json`. Solange dieses Repository privat ist, ist die
> Marketplace-Installation nicht möglich; nutze in diesem Fall die manuelle Installation.

### Über HACS (bis Home Assistant 2026.10)

1. HACS öffnen → **Integrationen** → Menü (⋮) → **Benutzerdefinierte Repositories**
2. URL dieses Repositories eintragen, Kategorie **Integration** wählen
3. **KeyHelp** installieren und Home Assistant neu starten

### Manuell

Den Ordner `custom_components/keyhelp` nach `/config/custom_components/keyhelp` kopieren und
Home Assistant neu starten.

## Einrichtung

1. In KeyHelp die API aktivieren: **Adminbereich → Konfiguration → API** und einen
   API-Schlüssel anlegen. Optional die IP-Adresse von Home Assistant als Beschränkung setzen.
2. In Home Assistant: **Einstellungen → Geräte & Dienste → Integration hinzufügen → KeyHelp**.
3. Host, API-Schlüssel und die SSL-Prüfung angeben.

Hinweise:

- Der Host darf ohne Schema angegeben werden, `https://` und `/api/v2` werden ergänzt
  (`panel.example.com`, `https://panel.example.com:8443`, ...).
- Bei einem selbstsignierten Zertifikat die SSL-Prüfung deaktivieren. HTTP überträgt den
  API-Schlüssel unverschlüsselt und sollte nur in einem vertrauenswürdigen Netz verwendet werden.
- `401` bedeutet ein ungültiger Schlüssel, `403` eine nicht freigegebene IP-Adresse.
- Während eines Webserver-Reloads antwortet die API mit `500`, `502` oder `503`. Die
  Integration wiederholt lesende und idempotente Anfragen (GET, PUT, DELETE) automatisch
  nach einer und nach drei Sekunden. Ein POST (z. B. Neustart) wird nie wiederholt.

## Optionen

| Option | Standard | Bereich | Bedeutung |
| --- | --- | --- | --- |
| Abfrageintervall Server | 60 s | 30–600 | Serverinformationen |
| Kundenkonten überwachen | an | – | legt je Konto ein Gerät an |
| Abfrageintervall Kunden | 300 s | 60–3600 | Kunden und deren Auslastung |
| Abfrageintervall Traffic | 900 s | 60–86400 | Traffic-Statistik je Kunde |
| Sicherungsvorgänge überwachen | an | – | Sicherungsstatus und -fortschritt |
| Gesperrte IP-Adressen überwachen | an | – | Fail2Ban-Sperren |

Änderungen an den Optionen laden den Eintrag automatisch neu.

Ist **Kundenkonten überwachen** aus, entfernt die Integration die Client-Geräte samt Entitäten.
Beim Ausschalten fragt sie, ob der Zustandsverlauf der Kunden-Entitäten gelöscht werden soll.
Beim erneuten Einschalten fragt sie, ob der vorhandene Verlauf fortgesetzt werden soll; bei
„Nein“ erhalten die Entitäten neue Entity-IDs (`_2`, `_3`, …) und der Verlauf beginnt neu.

## Dienste

Alle Dienste sind Administratoren vorbehalten. Automatisierungen ohne Benutzerkontext
(z. B. zeitgesteuerte Automationen) bleiben davon unberührt.

| Dienst | Feld | Beschreibung |
| --- | --- | --- |
| `keyhelp.reboot_server` | – | Startet den Server nach vier Sekunden neu |
| `keyhelp.unban_ip` | `ip` | Entfernt eine IP-Adresse aus allen Fail2Ban-Jails |
| `keyhelp.create_login_url` | `client` | Erzeugt eine 60 Minuten gültige Anmelde-URL |
| `keyhelp.set_client_suspended` | `client`, `suspended` | Sperrt ein Kundenkonto oder hebt die Sperre auf |

`client` akzeptiert die Kunden-ID oder den Benutzernamen. Sind mehrere KeyHelp-Server
eingerichtet, muss `config_entry` angegeben werden.

Beispiel:

```yaml
service: keyhelp.create_login_url
data:
  client: "mustermann"
response_variable: login
```

Mit mehreren KeyHelp-Servern:

```yaml
service: keyhelp.unban_ip
data:
  config_entry: 01JXXXXXXXXXXXXXXX
  ip: "203.0.113.7"
```

## Entitäten

Die Entitäten des Servers gehören zum Gerät `KeyHelp <Hostname>`. Kundenkonten erscheinen als
Untergeräte mit dem Benutzernamen als Gerätenamen und sind über das Gerät des Servers
verknüpft. Neue Kundenkonten erhalten ihre Entitäten automatisch beim nächsten Abruf.

## Fehlerbehebung

- **`cannot_connect`**: Host, Port und Firewall prüfen. Die API erwartet HTTPS.
- **`invalid_auth`**: Schlüssel in KeyHelp neu erzeugen und über die Reparatur-Aufforderung
  in Home Assistant eintragen.
- **`ip_not_allowed`**: Die IP-Beschränkung des Schlüssels um die IP-Adresse von Home Assistant
  erweitern (oder die Beschränkung entfernen).

## Sicherheit

Der API-Schlüssel liegt im Klartext in der HA-Konfiguration (HA-Standard) und wird nur per
HTTPS-Header übertragen. Die TLS-Prüfung sollte aktiv bleiben; HTTP ist nur in vertrauenswürdigen
Netzen sinnvoll, die Integration warnt beim Start davor. Der gespeicherte Schlüssel wird nicht in
Formulare vorausgefüllt; beim Umkonfigurieren bedeutet ein leeres API-Key-Feld, dass der bestehende
Schlüssel beibehalten wird. HTTP-Weiterleitungen werden nicht verfolgt, damit der Schlüssel nicht
an ein anderes Ziel gelangen kann. Alle Dienste sind Administratoren vorbehalten; Aufrufe ohne
Benutzerkontext (Automationen) bleiben erlaubt.

Diagnosedateien enthalten personenbezogene Kundendaten (Benutzername, ggf. Name/E-Mail,
Statistiken, Traffic). Sie sind für den Support gedacht und sollten nur mit passendem
Empfängerkreis geteilt werden. Von `keyhelp.create_login_url` erzeugte Anmelde-URLs sind
zeitlich begrenzte Trägertokens: nicht persistieren und nicht breit verteilen.

Details, Restrisiken und Empfehlungen: [SECURITY_AUDIT.md](SECURITY_AUDIT.md).

## Mitwirken

Die Tests nutzen `pytest` und `pytest-homeassistant-custom-component`:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements_test.txt
pytest
```

Unter Windows benötigen die Home-Assistant-Testwerkzeuge zwei kleine POSIX-Shims (`fcntl`,
`resource`) sowie ein entschärftes Socket-Blocking; beides liegt lokal in `.testshims/` (nicht
Teil des Repositories):

```powershell
$env:PYTHONPATH = ".testshims;$PWD"
$env:TEMP = "$PWD\.tmp"
.venv313\Scripts\python.exe -m pytest -q
```

Auf Linux, macOS und WSL laufen die Tests ohne diese Anpassungen.

---

Created in DeepAI Code.
