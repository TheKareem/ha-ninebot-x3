# Segway GT3 D für Home Assistant

[Mit HACS installieren](#hacs) · [Manuelle Installation](#direkt-aus-dem-installationspaket) · [Alle Entitäten](ENTITAETEN.md) · [ESPHome-Beispiel](examples/esphome-bluetooth-proxy.yaml) · [Quellen](NOTICE.md)

Diese eigenständige Integration liest einen Segway SuperScooter **GT3 D** über Bluetooth Low Energy aus. Die Gen2-Anmeldung verwendet das vorhandene BLE-Passwort. Im Betrieb brauchen weder Home Assistant noch der Scooter eine Segway-Cloud-Verbindung. Für den erstmaligen Download der Python-Abhängigkeiten und HACS-Updates ist üblicherweise Internetzugang nötig.

### Was du bekommst

- Automatische Erkennung für die 14-stelligen BLE-Namen mit `03SDH` (am GT3 D erprobt) und `03SDG` (veröffentlichtes Profil). Die Einrichtung prüft die Seriennummer und liest einen Messwert. Andere Modelle wie GT3 Pro werden nicht unterstützt.
- Ein Gerät mit Sensoren, Binärsensoren und einer Schaltfläche für die vollständige Abfrage. Die 121 Basiseinträge umfassen 60 standardmäßig aktive Entitäten. Diagnose-Rohwerte und ungeprüfte Felder lassen sich einzeln aktivieren.
- Deutsche und englische Oberfläche, konfigurierbare Intervalle, lokale und entfernte Bluetooth-Adapter über [Home Assistants Bluetooth-Verwaltung](https://contributors.home-assistant.io/core/integrations/bluetooth/).
- Die Integration sendet Anmelde- und Leseanfragen. Sie registriert kein neues Passwort, ändert keine Fahrzeugeinstellungen und enthält keine Fahr-, Sperr- oder Firmwarebefehle.

## Installation

Vorausgesetzt werden Home Assistant Core ab **2026.12.0**, die Bluetooth-Integration mit mindestens einem verbindungsfähigen Adapter und ein vorhandenes 16-Byte-Gen2-Passwort. Getestet mit Home Assistant Core 2026.12.3 und Python 3.14. Es ist kein zusätzliches Python-Skript auf dem ESP erforderlich.

### Direkt aus dem Installationspaket

1. Lade den Quellcode über **Code → Download ZIP** herunter. Entpacke den Ordner `custom_components/segway_gt3` in den Ordner `custom_components` deines Home-Assistant-Konfigurationsverzeichnisses. Prüfe den Pfad `/config/custom_components/segway_gt3/manifest.json`.
2. Starte Home Assistant vollständig neu.
3. Schalte den Scooter ein und trenne andere aktive Bluetooth-Verbindungen zum Scooter. Öffne **Einstellungen → Geräte & Dienste**. Richte das entdeckte Gerät ein. Alternativ wähle **Integration hinzufügen → Segway GT3 D** und das Fahrzeug anhand der letzten vier Zeichen aus.
4. Übernimm aus dem eigenen Sitzungsexport nur den Wert des Felds `password` ohne Anführungszeichen. Das Eingabefeld akzeptiert 32 Hexzeichen oder Base64 für 16 Byte. Home Assistant ermittelt die Adresse selbst. Die macOS-Geräte-UUID und die komplette JSON-Datei werden nicht benötigt.
5. Prüfe nach der ersten Abfrage **Akkustand**, **Akkuspannung**, **Zellspannungsdifferenz** und den Zeitstempel der letzten erfolgreichen Abfrage. Unter **Konfigurieren** kannst du Intervalle und optionale Messungen anpassen.

Das Passwort wird wie andere Zugangsdaten im lokalen Konfigurationseintrag gespeichert. Beschränke den Zugriff auf `.storage` und schütze die Backups. Teile weder den Sitzungsexport noch Konfigurationseinträge in einem Issue. Die integrierte Diagnose enthält nur Statusdaten, Optionen und Feldnamen. Über **Neu konfigurieren** lässt sich ein geändertes Passwort erneut prüfen.

### HACS

[**Segway GT3 D direkt in HACS öffnen**](https://my.home-assistant.io/redirect/hacs_repository/?owner=TheKareem&repository=ninebot-x3-ha&category=integration)

Die Integration wird als [benutzerdefiniertes Repository](https://www.hacs.xyz/docs/faq/custom_repositories/) angeboten. Falls der Direktlink nicht funktioniert, öffne **HACS → ⋮ → Benutzerdefinierte Repositories**. Füge `https://github.com/TheKareem/ninebot-x3-ha` als Typ **Integration** hinzu. Lade **Segway GT3 D** herunter, starte Home Assistant neu und folge den Schritten 3 bis 5 oben. Nutze pro Installation genau eine Kopie der Komponente.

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

| Bereich | Auswertung |
|---|---|
| Hauptakku | Der Hauptsensor liest den BMS-Wert 0x8F. Der separate VCU-Wert 0x55 kann direkt nach dem Verbindungsaufbau abweichen. Die Integration liest bei mehr als fünf Prozentpunkten Abweichung oder bei einem Fehlercode nach zwei Sekunden erneut VCU-Akku, Reichweite und Fehlercode. |
| Zellen | 13 Spannungen aus demselben Block. Minimum, Maximum, Summe und Differenz erscheinen nur bei 13 plausiblen Gruppen. Die Differenz zur Packspannung ist vorzeichenbehaftet. |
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
