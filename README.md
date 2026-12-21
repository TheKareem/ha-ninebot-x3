# ninebot-x3-ha

[Umstieg von 1.x](#umstieg-von-1x-auf-20) · [Mit HACS installieren](#hacs) · [Manuelle Installation](#direkt-aus-dem-installationspaket) · [Alle Entitäten](ENTITAETEN.md) · [ESPHome-Beispiel](examples/esphome-bluetooth-proxy.yaml) · [Quellen](NOTICE.md)

Lokale Home-Assistant-Integration für **Segway und Ninebot X3**. Sie liest Scooter der dritten Generation über Bluetooth Low Energy aus. Das Fahrzeugmodell bestimmt den Leseplan. Die Anmeldung verwendet ein vorhandenes BLE-Passwort oder den integrierten Kopplungsassistenten. Im Betrieb ist keine Segway-Cloud erforderlich. Für die Erstinstallation und Updates wird üblicherweise Internetzugang benötigt.

## Modelle und Teststand

| Profil | Automatische Erkennung über BLE-Namensanfang | Zellgruppen | Basisentitäten | Stand |
|---|---|---:|---:|---|
| GT3 D | `03SD` | 13 | 121 | Direkt am Fahrzeug mit `03SDH` erprobt |
| GT3 | `03SE` | 13 | 60 | Experimentell |
| GT3 Pro | `03GG` | 20 | 70 | 40-Byte-Zellblock nach scootscoot, simuliert |
| F3 / F3 Pro | `1EFE`, `1EFD`, `1EFK`, `1EFJ` | 13 | 60 | Experimentell |
| MAX G3 / G3 Plus | `1CGA`, `1CGB`, `1CGI` | 13 | 60 | Experimentell, BMS 0x07 oder 0x22 |
| ZT3 Pro | `1K1E`, `1K1D`, `1K1I` | 13 | 60 | Experimentell |
| E3 / E3 Pro | Manuelle Profilwahl | – | 24 | Experimentell, nur Akku und Verbindungsdaten |
| Weitere X3-Varianten | Manuelle Profilwahl | – | 42 | Experimentelles Basisprofil ohne feste Zellzahl |

Die Tabelle beschreibt den implementierten Leseplan. Bei den experimentellen Profilen stehen eine Anmeldung am jeweiligen Fahrzeug und die Prüfung von Registerbelegung, Zellzahl und Einheiten noch aus. Datenumfang und BLE-Namen können je nach Land und Firmware abweichen. Die Präfixe sind Hinweise aus den [Modellquellen](NOTICE.md). Die Einrichtung prüft die Seriennummer und verlangt eine plausible Antwort auf eine Leseanfrage.

- Home Assistant verwaltet lokale Adapter und aktive ESPHome Bluetooth Proxys über die [Bluetooth-Integration](https://contributors.home-assistant.io/core/integrations/bluetooth/).
- Es gibt Sensoren, Binärsensoren und eine Schaltfläche für die vollständige Abfrage. Die automatische Suche und die Messwertabfragen ändern keine Einstellungen am Scooter. Nur der ausdrücklich bestätigte Kopplungsassistent kann ein BLE-Passwort setzen.

## Umstieg von 1.x auf 2.0

Ab Version 2.0 ist die interne Home-Assistant-Kennung `ninebot_x3`. Der Name in HACS bleibt **ninebot-x3-ha**. Wer noch keinen Scooter eingerichtet hat, kann direkt mit der [Installation](#installation) beginnen.

**Vorhandene Scooter-Einträge vor dem Umstieg behalten.** Die neue Integration liest bei der Übernahme die gespeicherten Zugangsdaten und Optionen aus dem jeweiligen alten Eintrag.

1. Sichere deine Home-Assistant-Konfiguration. Installiere das Update über HACS oder kopiere den neuen Ordner `custom_components/ninebot_x3`. Falls der alte Code-Ordner `custom_components/segway_gt3` noch vorhanden ist, verschiebe ihn aus `custom_components` in deine Sicherung. Bearbeite keine Dateien in `.storage`.
2. Starte Home Assistant neu. Der alte Eintrag kann vorübergehend als nicht geladen erscheinen.
3. Wähle **Einstellungen → Geräte & Dienste → Integration hinzufügen → ninebot-x3-ha**. Wähle den bisherigen Scooter und bestätige **Übernehmen**. Das funktioniert auch ohne Bluetooth-Empfang. Wiederhole die Übernahme für jeden weiteren Scooter.
4. Prüfe deine Geräte und Automationen. Die Übernahme überträgt das BLE-Passwort, die Optionen, den Gerätenamen sowie bestehende Geräte- und Entitäts-IDs. Erst nach Einrichtung der Plattformen wird der alte Eintrag ersetzt. Die ID des Konfigurationseintrags ändert sich. Passe direkte Verweise auf diese ID oder auf die frühere Domain bei Bedarf an.

Wenn du statt der Übernahme eine Passwortabfrage siehst, prüfe zuerst, ob du das richtige Fahrzeug ausgewählt hast und der bisherige Eintrag noch existiert. Abbrechen vor dem Bestätigen lässt ihn unverändert.

## Erneut suchen

Öffne **Einstellungen → Geräte & Dienste → Integration hinzufügen → ninebot-x3-ha**. Wenn Home Assistant keinen neuen Kandidaten im Bluetooth-Cache hat, fordert die Integration eine aktive Suche von zwölf Sekunden an. Bei leerem Ergebnis oder einem Zeitlimit bleibt der Dialog geöffnet. Wähle **Erneut suchen**. Bei mehreren Geräten kannst du die Suche auch über den letzten Eintrag in der Auswahlliste wiederholen. Bereits konfigurierte Scooter werden ausgeblendet. Für einen schon eingerichteten Scooter verwende die Schaltfläche **Alle Messwerte aktualisieren** auf der Geräteseite.

Schalte den Scooter ein, trenne andere Bluetooth-Apps und stelle sicher, dass ein aktiver Adapter oder Proxy in Reichweite ist. Ab Version 2.1 wertet die Suche die Meldungen aller Empfänger für dieselbe Adresse aus. Im Bluetooth-Monitor unter **Einstellungen → Bluetooth → Advertisements** kannst du prüfen, ob der Scooter überhaupt empfangen wird.

- **Vollständiger BLE-Name** – Wähle dein Modell anhand der letzten vier Zeichen aus.
- **Name fehlt oder ist gekürzt** – Wähle einen passenden Vorschlag mit Fragezeichen oder **Adresse und Seriennummer eingeben**. Verwende die Bluetooth-Adresse aus Home Assistant und den vollständigen BLE-Namen vom Typenschild. Die macOS-Geräte-UUID ist keine Bluetooth-Adresse. Auch andere Geräte können BLE UART verwenden. Prüfe die Adresse vor der Anmeldung. Die Integration verbindet sich nur mit dem ausgewählten Gerät und prüft beim Einrichten die Seriennummer und eine Messung.
- **Keine Treffer** – Der Dialog zeigt die Anzahl verbindungsfähiger Scanner, die Anzahl gespeicherter BLE-Adressen und mögliche Kandidaten ohne Verbindungsweg. Beim GT3 D wurden Herstellerkennung `0x434E` und Nordic UART beobachtet. Ein möglicher Treffer ist noch kein bestätigter Scooter. Wenn Home Assistant die Adresse nicht empfängt, schalte den Scooter direkt neben dem Empfänger ein und wiederhole die Suche. Prüfe für den Namensempfang den Scanmodus und für den Datenabruf die aktiven GATT-Verbindungen des Proxys.

## Kopplungsassistent

Seit Version 2.2 gibt es den Assistenten bei der Einrichtung, bei **Neu konfigurieren** und bei erneuter Anmeldung. Eine bestehende Anmeldung lässt sich mit dem Feld `password` aus einem eigenen Sitzungsexport weiterverwenden. Bei der Neukopplung handelt Home Assistant mit dem Scooter ein Passwort aus. Der Assistent liest keine Schlüssel aus anderen Apps aus.

**Eine neue Kopplung kann anderen Apps den Zugang entziehen.** Sichere einen vorhandenen Sitzungsexport vor dem Wechsel. Manche Geräte lehnen eine erneute Kopplung ab. Verwende dann das bisherige Passwort.

1. Wähle deinen Scooter aus und kontrolliere das Modell und die letzten vier Zeichen der Seriennummer. Bleibe neben dem eingeschalteten, stehenden Scooter und trenne andere Bluetooth-Apps.
2. Wähle das BLE-Protokoll. Beim getesteten GT3 D war es **Gen2**. Lasse das Passwortfeld leer und gehe weiter.
3. Überprüfe die BLE-Adresse. Wähle **Neues BLE-Passwort mit dem Scooter vereinbaren** und bestätige den Hinweis zum möglichen Zugangsverlust.
4. Sobald der Scooter dazu auffordert, bestätige **einmal** mit der Taste am Fahrzeug. Das Bestätigungsfenster dauert maximal 60 Sekunden. Home Assistant fragt währenddessen im Abstand von etwa zwei Sekunden mit demselben Passwort nach.
5. Lass das Fenster offen. Home Assistant meldet sich an, trennt die Verbindung und prüft nach erneuter Verbindung die Seriennummer und eine Messung. Erst danach wird der Eintrag erstellt oder aktualisiert.

**Bei einem Abbruch** öffnest du den Assistenten erneut und wählst zunächst **Gespeicherten Versuch prüfen, ohne neu zu koppeln**. Diese Aktion setzt kein Passwort. Vor der ersten Passwortanfrage legt Home Assistant eine private lokale Wiederherstellungskopie in `.storage` an. Ein unterbrochener Versuch bleibt dort für die Wiederaufnahme erhalten. Nach erfolgreicher Einrichtung entfernt die Integration die passende Kopie. Schütze den Konfigurationsordner und seine Sicherungen. Veröffentliche keine BLE-Mitschnitte oder Rohdatenprotokolle.

Der Ablauf orientiert sich an der [AuthV2-Referenz und CLI](NOTICE.md). Am GT3 D wurden der Ablauf mit der CLI und die Identitätsprüfung mit der HA-Komponente über macOS erprobt. Die vollständige Kopplung in Home Assistant wurde mit simuliertem Funkgerät getestet. Weitere Profile und die Kopplung über einen physischen ESPHome-Proxy sind experimentell.

## Installation

Vorausgesetzt werden Home Assistant Core ab **2026.12.0**, die Bluetooth-Integration mit mindestens einem verbindungsfähigen Adapter sowie ein vorhandenes BLE-Passwort oder einen Scooter, der die lokale Kopplung unterstützt. Getestet mit Home Assistant Core 2026.12.3 und Python 3.14. Es ist kein zusätzliches Python-Skript auf dem ESP erforderlich.

### Direkt aus dem Installationspaket

1. Lade den Quellcode über **Code → Download ZIP** herunter. Entpacke den Ordner `custom_components/ninebot_x3` in den Ordner `custom_components` deines Home-Assistant-Konfigurationsverzeichnisses. Prüfe den Pfad `/config/custom_components/ninebot_x3/manifest.json`.
2. Starte Home Assistant vollständig neu.
3. Schalte den Scooter ein und trenne andere aktive Bluetooth-Verbindungen zum Scooter. Öffne **Einstellungen → Geräte & Dienste**. Richte das entdeckte Gerät ein. Alternativ wähle **Integration hinzufügen → ninebot-x3-ha** und das Fahrzeug anhand der letzten vier Zeichen aus.
4. **Ohne Passwort** lässt du das Feld leer und folgst dem [Kopplungsassistenten](#kopplungsassistent). **Mit Passwort** wähle die BLE-Generation entsprechend dem Feld `gen` deines Sitzungsexports. Die Vorgabe ist ein Modellvorschlag. Übernimm aus dem eigenen Sitzungsexport nur den Wert des Felds `password` ohne Anführungszeichen. Das Eingabefeld akzeptiert 32 Hexzeichen oder Base64 für 16 Byte. Home Assistant ermittelt die Adresse selbst. Die macOS-Geräte-UUID und die komplette JSON-Datei werden nicht benötigt.
5. Prüfe nach der ersten Abfrage **Akkustand**, **Akkuspannung**, **Zellspannungsdifferenz** und den Zeitstempel der letzten erfolgreichen Abfrage. Unter **Konfigurieren** kannst du Intervalle und optionale Messungen anpassen.

Das Passwort wird wie andere Zugangsdaten im lokalen Konfigurationseintrag gespeichert. Beschränke den Zugriff auf `.storage` und schütze die Backups. Teile weder den Sitzungsexport noch Konfigurationseinträge in einem Issue. Die integrierte Diagnose enthält nur Statusdaten, Optionen und Feldnamen. Über **Neu konfigurieren** lässt sich ein geändertes Passwort erneut prüfen.

### HACS

[**ninebot-x3-ha direkt in HACS öffnen**](https://my.home-assistant.io/redirect/hacs_repository/?owner=TheKareem&repository=ninebot-x3-ha&category=integration)

Die Integration wird als [benutzerdefiniertes Repository](https://www.hacs.xyz/docs/faq/custom_repositories/) angeboten. Falls der Direktlink nicht funktioniert, öffne **HACS → ⋮ → Benutzerdefinierte Repositories**. Füge `https://github.com/TheKareem/ninebot-x3-ha` als Typ **Integration** hinzu. Lade **ninebot-x3-ha** herunter, starte Home Assistant neu und folge den Schritten 3 bis 5 oben. Nutze pro Installation genau eine Kopie der Komponente.

## ESPHome Bluetooth Proxy

Für einen bereits per ESPHome-API mit Home Assistant verbundenen ESP32 genügt der [YAML-Ausschnitt](examples/esphome-bluetooth-proxy.yaml). Ergänze vorhandene Abschnitte und installiere die aktualisierte Firmware, falls dein Proxy noch keine aktiven Verbindungen unterstützt.

```yaml
esp32_ble_tracker:

bluetooth_proxy:
  active: true
  cache_services: true
  connection_slots: 3
```

Der [ESPHome Bluetooth Proxy](https://esphome.io/components/bluetooth_proxy/) benötigt eine freie aktive GATT-Verbindung. Der Empfang von Werbepaketen allein reicht für die Messwerte nicht. Beim Einrichten kann aktives Scannen helfen, falls der Name im Scan-Response steht. Die Wahl der Funkquelle übernimmt Home Assistant bei jeder Sitzung. Auf dem ESP werden weder das BLE-Passwort noch die Seriennummer konfiguriert. Für die Funktionsprobe den Scooter neben dem Proxy einschalten und in Home Assistant die Bluetooth-Quelle sowie den Zeitstempel nach **Alle Messwerte aktualisieren** prüfen.

## Was die Messwerte bedeuten

Die folgenden Beobachtungen beziehen sich auf das erprobte GT3-D-Profil. Der Funktionsumfang anderer Modelle steht oben.

| Bereich | Auswertung |
|---|---|
| Hauptakku | Der Hauptsensor liest den BMS-Wert 0x8F. Der separate VCU-Wert 0x55 kann direkt nach dem Verbindungsaufbau abweichen. Die Integration liest bei mehr als fünf Prozentpunkten Abweichung oder bei einem Fehlercode nach zwei Sekunden erneut VCU-Akku, Reichweite und Fehlercode. |
| Zellen | Die Zellspannungen stammen aus einem Block. Zusammenfassungen erscheinen nur bei vollständig plausiblen 13 bzw. 20 Zellgruppen. Die Differenz zur Packspannung ist vorzeichenbehaftet. |
| Temperaturen | Acht BMS-Plätze, davon im Test sechs gültig. 4 und 8 lieferten 255 und sind voreingestellt deaktiviert. Die Temperatur des Steuergeräts kommt aus der VCU. |
| Fahrdaten | Kilometerstand, Geschwindigkeit, geschätzte Reichweite, Betriebs- und Fahrzeit folgen dem GT3-D-Profil. Die Reichweite schwankt auch im Stand. Rohwerte von Fahrt und Modi sind optional. |
| Leistung | Die Akkuleistung ist Spannung mal vorzeichenbehaftetem Strom. Um die geschätzte Ladeleistung und den Binärsensor für das Laden zu erhalten, während einer echten Ladung im Stand manuell aktualisieren und das gemessene Stromvorzeichen in den Optionen wählen. Erst oberhalb von 0,15 A in Laderichtung gilt Laden als aktiv. Bei Bewegung oder unbekannter Geschwindigkeit bleibt die Schätzung unverfügbar. Die Netzleistung des Ladegeräts ist damit nicht messbar. |
| Alterung | Zyklen, Tiefentladungen, Kapazität und Restkapazität werden nach Profil angezeigt. Restkapazität geteilt durch Bezugsgröße beschreibt den Ladestand. Für die Akkugesundheit (SOH) ist keine verifizierte Kennzahl bekannt. |
| Fehler und Wartung | Numerische Codes und Binärsensoren für Werte ungleich null. Beim lokalen Test erschien kurzzeitig 10, danach 0. Die Bedeutung ist ungeklärt. Der optionale Sensor „Fehlercode bei Verbindungsbeginn“ bewahrt die erste Ablesung der jeweiligen Sitzung. Bei fehlender Kontrollantwort bleibt der erste gültige Wert erhalten. |
| Diagnose | Die vollständige Abfrage umfasst 82 Feldnamen auf 81 unterschiedlichen Registerblöcken. VCU 0x31 hat zwei Namen. Im direkten Test reagierten 80 Blöcke. TFT 0x01 blieb ohne gültige Antwort. Hexwerte sind Rohdaten. Die Restladezeit ergab auch bei 0 A einen Wert und ist ungeprüft. |
| Zusatzakku | Die optionale Prüfung verlangt eine eigene plausible Batteriekennung und Spannung. Eine Firmwareangabe allein genügt nicht. Die 19 zusätzlichen Entitäten sind experimentell und wurden mit simulierten Antworten getestet. |

## Intervalle und Ausfälle

- Alle 30 Sekunden prüft Home Assistant seinen Bluetooth-Cache. Der Scooter wird bei Erreichbarkeit standardmäßig alle 10 Minuten im Stand und alle 120 Sekunden bei Bewegung oder mehr als 0,15 A Strombetrag kontaktiert. Das Intervall beginnt nach Abschluss einer Sitzung und kann sich um einen Prüftakt verlängern.
- Eine vollständige Diagnose erfolgt beim Start, auf Knopfdruck und regulär frühestens nach 60 Minuten bei der nächsten fälligen Messung. Zwischenzeitlich bleiben die zuletzt gelesenen Diagnosen erhalten. Das Aktivieren zusätzlicher Rohwert-Entitäten ändert den Leseplan nicht.
- Bei **0 Minuten im Stand** erfolgt die nächste reguläre Abfrage beim Wiedererscheinen oder manuell. Nach 15 Minuten werden ruhende Livewerte als veraltet behandelt. Bei dauerhaft erreichbarem Scooter wird ein Ladebeginn in diesem Modus erst nach einer neuen Abfrage erkannt.
- Jede Sitzung endet nach dem Lesen. Unvollständige Messungen werden feldweise verworfen. Bei einem Verbindungsfehler werden die aktuellen Messwerte unverfügbar. Die Wartezeit steigt stufenweise von 30 Sekunden bis auf fünf Minuten. Bei eindeutig abgelehnter Anmeldung fordert Home Assistant neue Zugangsdaten an.
- **In Bluetooth-Reichweite** zeigt den Zustand des HA-Bluetooth-Caches. Dieser kann dem tatsächlichen Empfang nachlaufen. Prüfe für Automationen zusätzlich **Aktuelle Messung verfügbar** und den Zeitpunkt der letzten erfolgreichen Messung.

## Tests und Grenzen

Die Komponente wurde an einem GT3 D mit dem Präfix `03SDH` direkt über macOS-Bluetooth ausgelesen. In Home Assistant Core wurden Konfigurationsfluss, Plattformen, Geräteerkennung, Fehlerfälle und Entladen mit simulierter Funkverbindung getestet. Eine Ende-zu-Ende-Prüfung mit einem physischen ESPHome-Proxy und eine Kalibrierung während eines Ladevorgangs stehen aus.

Verwende für die lokale Entwicklung Python 3.14 in einer separaten virtuellen Umgebung und führe diese Befehle im Repository-Ordner aus.

```sh
python -m pip install -r requirements-test.txt
python -m pytest -q
ruff check .
ruff format --check .
```

Die Tests verwenden synthetische Registerdaten und benötigen weder ein Fahrzeug noch ein Passwort. Der Workflow führt zusätzlich die HACS-Prüfung und Hassfest auf GitHub aus. [Lizenz](LICENSE) und [Quellen](NOTICE.md).
