# ha-ninebot-x3

[Umstieg auf 3.0](#umstieg-auf-30) · [Mit HACS installieren](#hacs) · [Manuelle Installation](#direkt-aus-dem-installationspaket) · [Alle Entitäten](ENTITAETEN.md) · [ESPHome-Beispiel](examples/esphome-bluetooth-proxy.yaml) · [Quellen](NOTICE.md)

Lokale Home-Assistant-Integration für **Segway und Ninebot X3**. Sie liest Scooter der dritten Generation über Bluetooth Low Energy aus. Das Fahrzeugmodell bestimmt den Leseplan. Der integrierte Kopplungsassistent erzeugt bei jedem Kopplungsversuch ein neues BLE-Passwort. Im Betrieb ist keine Segway-Cloud erforderlich. Für die Erstinstallation und Updates wird üblicherweise Internetzugang benötigt.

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

## Umstieg auf 3.0

Das Repository und die Integration heißen jetzt **ha-ninebot-x3**. Home Assistant verwendet ab 3.0 die Kennung `ha_ninebot_x3`. Wenn du noch keinen Scooter eingerichtet hast, genügt die [Installation](#installation).

1. Sichere deine Home-Assistant-Konfiguration. **Behalte den bisherigen Scooter-Eintrag unter Geräte & Dienste.** Er wird für die Übernahme aus `ninebot_x3` (2.x) oder `segway_gt3` (1.x) benötigt.
2. Installiere [ha-ninebot-x3 über HACS](#hacs). Falls HACS den Wechsel der Kennung beim Update ablehnt, entferne nur das alte Paket in HACS und installiere das neue Repository als Integration. Bei manueller Installation verschiebe den alten Komponentenordner aus `custom_components` in deine Sicherung und installiere `custom_components/ha_ninebot_x3`.
3. Starte Home Assistant neu. Der alte Eintrag kann vorübergehend als nicht geladen erscheinen. Bearbeite keine Dateien in `.storage`.
4. Schalte den Scooter ein. Wähle **Einstellungen → Geräte & Dienste → Integration hinzufügen → ha-ninebot-x3** und den bisherigen Scooter. Prüfe die aus den alten Einstellungen übernommenen Zeiten in Sekunden. Folge dem [Kopplungsassistenten](#kopplungsassistent). **Die Übernahme setzt ein neues BLE-Passwort.** Wiederhole diesen Schritt für jeden weiteren Scooter.
5. Prüfe Geräte und Automationen. Die Übernahme erhält Optionen, Gerätenamen sowie bestehende Geräte- und Entitäts-IDs. Erst nach erfolgreicher Einrichtung der Plattformen wird der alte Eintrag entfernt. Direkte Verweise auf die alte Kennung oder die ID des Konfigurationseintrags musst du gegebenenfalls anpassen.

## Erneut suchen

Öffne **Einstellungen → Geräte & Dienste → Integration hinzufügen → ha-ninebot-x3**. Wenn Home Assistant keinen neuen Kandidaten im Bluetooth-Cache hat, fordert die Integration eine aktive Suche von zwölf Sekunden an. Bei leerem Ergebnis oder einem Zeitlimit bleibt der Dialog geöffnet. Wähle **Erneut suchen**. Bei mehreren Geräten kannst du die Suche auch über den letzten Eintrag in der Auswahlliste wiederholen. Bereits konfigurierte Scooter werden ausgeblendet. Für einen schon eingerichteten Scooter verwende die Schaltfläche **Alle Messwerte aktualisieren** auf der Geräteseite.

Schalte den Scooter ein, trenne andere Bluetooth-Apps und stelle sicher, dass ein aktiver Adapter oder Proxy in Reichweite ist. Ab Version 2.1 wertet die Suche die Meldungen aller Empfänger für dieselbe Adresse aus. Im Bluetooth-Monitor unter **Einstellungen → Bluetooth → Advertisements** kannst du prüfen, ob der Scooter überhaupt empfangen wird.

- **Vollständiger BLE-Name** – Wähle dein Modell anhand der letzten vier Zeichen aus.
- **Name fehlt oder ist gekürzt** – Wähle einen passenden Vorschlag mit Fragezeichen oder **Adresse und Seriennummer eingeben**. Verwende die Bluetooth-Adresse aus Home Assistant und den vollständigen BLE-Namen vom Typenschild. Die macOS-Geräte-UUID ist keine Bluetooth-Adresse. Auch andere Geräte können BLE UART verwenden. Prüfe die Adresse vor der Anmeldung. Die Integration verbindet sich nur mit dem ausgewählten Gerät und prüft beim Einrichten die Seriennummer und eine Messung.
- **Keine Treffer** – Der Dialog zeigt die Anzahl verbindungsfähiger Scanner, die Anzahl gespeicherter BLE-Adressen und mögliche Kandidaten ohne Verbindungsweg. Beim GT3 D wurden Herstellerkennung `0x434E` und Nordic UART beobachtet. Ein möglicher Treffer ist noch kein bestätigter Scooter. Wenn Home Assistant die Adresse nicht empfängt, schalte den Scooter direkt neben dem Empfänger ein und wiederhole die Suche. Prüfe für den Namensempfang den Scanmodus und für den Datenabruf die aktiven GATT-Verbindungen des Proxys.

## Kopplungsassistent

Ab Version 2.3 erzeugt Home Assistant bei jeder bestätigten Kopplung ein neues zufälliges 16-Byte-Passwort. Das gilt auch beim Wiederholen, bei der Übernahme aus früheren Versionen, bei **Neu konfigurieren** und bei erneuter Anmeldung. **Andere Apps können dadurch ihren Zugang verlieren.** Das Ändern der Abfrageintervalle unter **Konfigurieren** erfordert keine neue Kopplung.

1. Wähle deinen Scooter aus. Bei einem unbekannten BLE-Namen wählst du zusätzlich das Modell vom Typenschild. Home Assistant wählt das BLE-Protokoll automatisch anhand des Modellprofils aus. Bei bestehenden Einträgen bleibt die bereits bestätigte Protokollversion erhalten.
2. Prüfe die BLE-Adresse und die letzten vier Zeichen der Seriennummer. Bleibe neben dem eingeschalteten, stehenden Scooter und trenne andere Bluetooth-Apps.
3. Bei der Ersteinrichtung oder Übernahme kannst du die [Abfrageintervalle](#intervalle-und-ausfälle) in Sekunden einstellen. Bestätige die neue Kopplung in Home Assistant. Sobald das Display dich dazu auffordert, drücke die Taste am Scooter einmal innerhalb von 60 Sekunden.
4. Lass das Fenster offen. Die Statusabfragen während der Tastenbestätigung gehören zum selben Versuch. Home Assistant verbindet sich anschließend erneut und prüft die Seriennummer und eine Messung, bevor es den Eintrag erstellt oder aktualisiert.

Ein abgebrochener Versuch kann den vorherigen Zugang bereits geändert haben. Bestätige für einen erneuten Versuch die Kopplung nochmals. Die Integration überschreibt die private temporäre Datei in `.storage` mit einem frischen Passwort, sobald sie die Seriennummer geprüft hat. Nach erfolgreicher Einrichtung entfernt sie die passende Zwischenkopie. Reguläre Messungen und automatische Wiederverbindungen verwenden das verifizierte Passwort.

Der Ablauf orientiert sich an der [AuthV2-Referenz und CLI](NOTICE.md). Am GT3 D wurden der Ablauf mit der CLI und die Identitätsprüfung mit der HA-Komponente über macOS erprobt. Die vollständige Kopplung in Home Assistant wurde mit simuliertem Funkgerät getestet. Weitere Profile und die Kopplung über einen physischen ESPHome-Proxy sind experimentell.

## Installation

Vorausgesetzt werden Home Assistant Core ab **2026.12.0**, die Bluetooth-Integration mit mindestens einem verbindungsfähigen Adapter sowie ein Scooter, der die lokale Kopplung unterstützt. Getestet mit Home Assistant Core 2026.12.3 und Python 3.14. Es ist kein zusätzliches Python-Skript auf dem ESP erforderlich.

### Direkt aus dem Installationspaket

1. Lade den Quellcode über **Code → Download ZIP** herunter. Entpacke den Ordner `custom_components/ha_ninebot_x3` in den Ordner `custom_components` deines Home-Assistant-Konfigurationsverzeichnisses. Prüfe den Pfad `/config/custom_components/ha_ninebot_x3/manifest.json`.
2. Starte Home Assistant vollständig neu.
3. Schalte den Scooter ein und trenne andere aktive Bluetooth-Verbindungen zum Scooter. Öffne **Einstellungen → Geräte & Dienste**. Richte das entdeckte Gerät ein. Alternativ wähle **Integration hinzufügen → ha-ninebot-x3** und das Fahrzeug anhand der letzten vier Zeichen aus.
4. Folge dem [Kopplungsassistenten](#kopplungsassistent) und bestätige die Aufforderung am Scooter.
5. Prüfe nach der ersten Abfrage **Akkustand**, **Akkuspannung**, **Zellspannungsdifferenz** und den Zeitstempel der letzten erfolgreichen Abfrage. Unter **Konfigurieren** kannst du Intervalle und optionale Messungen anpassen.

Das Passwort wird wie andere Zugangsdaten im lokalen Konfigurationseintrag gespeichert. Beschränke den Zugriff auf `.storage` und schütze die Backups. Teile weder den Sitzungsexport noch Konfigurationseinträge in einem Issue. Die integrierte Diagnose enthält nur Statusdaten, Optionen und Feldnamen. **Neu konfigurieren** startet die Einrichtung einer neuen Kopplung.

### HACS

[**ha-ninebot-x3 direkt in HACS öffnen**](https://my.home-assistant.io/redirect/hacs_repository/?owner=TheKareem&repository=ha-ninebot-x3&category=integration)

Die Integration wird als [benutzerdefiniertes Repository](https://www.hacs.xyz/docs/faq/custom_repositories/) angeboten. Falls der Direktlink nicht funktioniert, öffne **HACS → ⋮ → Benutzerdefinierte Repositories**. Füge `https://github.com/TheKareem/ha-ninebot-x3` als Typ **Integration** hinzu. Lade **ha-ninebot-x3** herunter, starte Home Assistant neu und folge den Schritten 3 bis 5 oben. Nutze pro Installation genau eine Kopie der Komponente.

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

Stelle die Zeiten bei der Einrichtung oder später unter **Einstellungen → Geräte & Dienste → ha-ninebot-x3 → Konfigurieren** für jeden Scooter einzeln ein. Alle Angaben sind ganze Sekunden.

| Einstellung | Standard | Bereich | Verwendung |
| --- | ---: | ---: | --- |
| Abfrage im Stand | 600 s | 0–86.400 s | Keine Bewegung und höchstens 0,15 A Strombetrag |
| Abfrage bei Fahrt oder Stromfluss | 120 s | 1–86.400 s | Geschwindigkeit über 0 oder Strombetrag über 0,15 A |
| Mindestabstand für Diagnosen | 3.600 s | 1–86.400 s | Zusätzliche Daten bei der nächsten fälligen Abfrage |

Für einen festen Abstand von **45 Sekunden** gib bei beiden Abfrageintervallen **45** ein. Die Wartezeit beginnt nach Abschluss der letzten Messung. Die Verbindung und das Auslesen benötigen zusätzliche Zeit. Die letzte Messung bestimmt den nächsten Abstand. Kurze Intervalle erhöhen Stromverbrauch und Bluetooth-Auslastung.

- **0 Sekunden im Stand** deaktiviert die regelmäßige Abfrage im Stand. Beim Wiedererscheinen oder auf Knopfdruck wird erneut gelesen. Nach 15 Minuten gelten ruhende Livewerte als veraltet. Ein Ladebeginn wird erst bei der nächsten Messung erkannt.
- Beim Start und über **Alle Messwerte aktualisieren** werden Diagnosen sofort mitgelesen. Zwischen den vollständigen Abfragen bleiben die zuletzt gelesenen Diagnosen erhalten. Das Aktivieren zusätzlicher Rohwert-Entitäten ändert den Leseplan nicht.
- Jede Sitzung endet nach dem Lesen. Unvollständige Messungen werden feldweise verworfen. Bei einem Verbindungsfehler werden die aktuellen Messwerte unverfügbar. Die Wartezeit steigt stufenweise von 30 Sekunden bis auf fünf Minuten. Bei eindeutig abgelehnter Anmeldung fordert Home Assistant zur erneuten Kopplung auf.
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
