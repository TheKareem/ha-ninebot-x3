# ha-ninebot-x3

Home-Assistant-Integration für **Segway- und Ninebot-Scooter der dritten Generation**. Sie liest Akku-, Fahr- und Diagnosewerte lokal über Bluetooth aus, ohne Segway-Cloud.

[![In HACS öffnen](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=TheKareem&repository=ha-ninebot-x3&category=integration)

## Funktionen

- **Akku:** Ladestand, Spannung, Strom, Leistung, Kapazität, Temperaturen und einzelne Zellspannungen
- **Fahrzeug:** Geschwindigkeit, Restreichweite, Kilometerstand, Fahrzeit, Fehler- und Warncodes
- **Einrichtung in Home Assistant:** Scooter werden automatisch gefunden und per Tastendruck gekoppelt. Ein vorhandener BLE-Schlüssel lässt sich weiterverwenden.
- **Letzte Werte bleiben sichtbar**, wenn der Scooter nicht verbunden ist, auch nach einem Neustart. Momentanwerte wie Geschwindigkeit und Strom werden dann unverfügbar.
- **Einstellbare Abfrageintervalle** für jeden Scooter und eine Schaltfläche zum sofortigen Aktualisieren
- **Größere Reichweite** über ESPHome Bluetooth Proxys

Der Umfang hängt vom Modell ab. Alle Werte stehen in der [Entitätenliste](ENTITAETEN.md).

## Modelle

| Modell | Zellspannungen | Stand |
|---|---:|---|
| GT3 D | 13 | Am Fahrzeug erprobt, voller Umfang |
| MAX G3 / G3 Plus | 13 | Verbindung am G3 bestätigt, Messwerte experimentell |
| ZT3 Pro | 13 | Verbindung bestätigt, Messwerte experimentell |
| GT3 | 13 | Experimentell |
| GT3 Pro | 20 | Experimentell |
| F3 / F3 Pro | 13 | Experimentell |
| E3 / E3 Pro | – | Experimentell, nur Akku- und Verbindungsdaten |
| Weitere X3-Modelle | – | Experimentell, Basiswerte |

Beim E3 und bei weiteren X3-Modellen wählst du das Modell während der Einrichtung selbst aus.

## Installation

Du brauchst Home Assistant ab **2026.12.0** und einen Bluetooth-Adapter oder aktiven Bluetooth Proxy in Reichweite des Scooters.

1. Öffne das Repository über die Schaltfläche oben in HACS. Alternativ füge `https://github.com/TheKareem/ha-ninebot-x3` unter **HACS → ⋮ → Benutzerdefinierte Repositories** als **Integration** hinzu.
2. Lade **ha-ninebot-x3** herunter und starte Home Assistant neu.

Ohne HACS kopierst du den Ordner `custom_components/ha_ninebot_x3` nach `/config/custom_components/` und startest Home Assistant neu.

## Scooter koppeln

1. Schalte den Scooter ein, stelle ihn in die Nähe des Empfängers und trenne andere Bluetooth-Apps.
2. Öffne **Einstellungen → Geräte & Dienste** und richte den gefundenen Scooter ein. Wird er nicht angezeigt, wähle **Integration hinzufügen → ha-ninebot-x3**.
3. Lass das Feld **BLE-Schlüssel** leer und bestätige die Kopplung. Drücke die Taste am Scooter **einmal**, sobald das Display dich dazu auffordert. Du hast dafür 60 Sekunden.

> [!IMPORTANT]
> Jede Kopplung setzt ein neues BLE-Passwort. Andere Apps können dadurch ihren Zugang verlieren. Trägst du stattdessen deinen vorhandenen BLE-Schlüssel ein (32 Hexadezimalzeichen), bleibt das Passwort unverändert und du musst keine Taste drücken.

Klappt die Verbindung später nicht mehr, kopple den Scooter unter **Konfigurieren → Neu verbinden** erneut. Einstellungen und Verlauf bleiben erhalten.

## Abfrageintervalle

Du änderst sie unter **Konfigurieren → Abfragen und Akku**. Kurze Intervalle erhöhen den Stromverbrauch.

| Einstellung | Standard |
|---|---:|
| Abfrage im Stand | 600 s (0 = aus) |
| Abfrage bei Fahrt oder Stromfluss | 120 s |
| Mindestabstand für Diagnosen | 3.600 s |

## ESPHome Bluetooth Proxy

Der Proxy muss aktive Verbindungen erlauben ([Beispieldatei](examples/esphome-bluetooth-proxy.yaml)):

```yaml
esp32_ble_tracker:

bluetooth_proxy:
  active: true
  cache_services: true
  connection_slots: 3
```

## Hilfe

- **Scooter wird nicht gefunden:** Schalte ihn direkt neben dem Empfänger ein und wähle **Erneut suchen**. Er erscheint erst, wenn Home Assistant seinen vollständigen Bluetooth-Namen empfängt.
- **Kopplung schlägt fehl:** Suche unter **Einstellungen → System → Protokolle** nach `Pairing attempt=` und füge diese Zeile einem [Issue](https://github.com/TheKareem/ha-ninebot-x3/issues) bei. Sie enthält weder Passwort noch Seriennummer.
- **Zugangsdaten schützen:** Das BLE-Passwort liegt lokal in `.storage`. Teile diese Dateien und deine Backups nicht.

Dieses Projekt steht unter der [MIT-Lizenz](LICENSE) und ist nicht mit Segway oder Ninebot verbunden. [Quellen und Lizenzhinweise](NOTICE.md)
