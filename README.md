# ha-ninebot-x3

[Mit HACS installieren](#hacs) · [Manuelle Installation](#direkt-aus-dem-installationspaket) · [Alle Entitäten](ENTITAETEN.md) · [ESPHome-Beispiel](examples/esphome-bluetooth-proxy.yaml) · [Quellen](NOTICE.md)

Lokale Home-Assistant-Integration für **Segway und Ninebot X3**. Sie liest Scooter der dritten Generation über Bluetooth Low Energy aus. Das Fahrzeugmodell bestimmt den Leseplan. Der integrierte Kopplungsassistent erzeugt bei jedem Kopplungsversuch ein neues BLE-Passwort oder verwendet einen vorhandenen BLE-Schlüssel. Im Betrieb ist keine Segway-Cloud erforderlich. Für die Erstinstallation und Updates wird üblicherweise Internetzugang benötigt.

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

## Erneut suchen

Öffne **Einstellungen → Geräte & Dienste → Integration hinzufügen → ha-ninebot-x3**. Wenn Home Assistant keinen neuen Kandidaten im Bluetooth-Cache hat, fordert die Integration eine aktive Suche von zwölf Sekunden an. Bei leerem Ergebnis oder einem Zeitlimit bleibt der Dialog geöffnet. Wähle **Erneut suchen**. Bei mehreren Geräten kannst du die Suche auch über den letzten Eintrag in der Auswahlliste wiederholen. Bereits konfigurierte Scooter werden ausgeblendet. Für einen schon eingerichteten Scooter verwende die Schaltfläche **Alle Messwerte aktualisieren** auf der Geräteseite.

Schalte den Scooter ein, trenne andere Bluetooth-Apps und stelle sicher, dass ein aktiver Adapter oder Proxy in Reichweite ist. Die Suche wertet die Meldungen aller Empfänger für dieselbe Adresse aus. Im Bluetooth-Monitor unter **Einstellungen → Bluetooth → Advertisements** kannst du prüfen, ob der Scooter überhaupt empfangen wird.

- **Vollständiger BLE-Name** – Wähle dein Modell anhand der letzten vier Zeichen aus.
- **Name fehlt oder ist gekürzt** – Ohne vollständigen BLE-Namen lässt sich der Scooter nicht koppeln und erscheint nicht in der Auswahl. Wähle **Erneut suchen**, bis der Name empfangen wird. Die Integration verbindet sich nur mit dem ausgewählten Gerät und prüft beim Einrichten die Seriennummer und eine Messung.
- **Keine Treffer** – Der Dialog zeigt die Anzahl verbindungsfähiger Scanner, die Anzahl gespeicherter BLE-Adressen und mögliche Kandidaten ohne Namen oder Verbindungsweg. Beim GT3 D wurden Herstellerkennung `0x434E` und Nordic UART beobachtet. Ein möglicher Treffer ist noch kein bestätigter Scooter. Wenn Home Assistant die Adresse nicht empfängt, schalte den Scooter direkt neben dem Empfänger ein und wiederhole die Suche. Prüfe für den Namensempfang den Scanmodus und für den Datenabruf die aktiven GATT-Verbindungen des Proxys.

## Kopplungsassistent

### Vorhandenen BLE-Schlüssel verwenden

Bei der Auswahl des Scooters gibt es das optionale Feld **BLE-Schlüssel**. Ein automatisch entdeckter Scooter zeigt es im ersten Schritt.

- **Feld leer** – Der Assistent koppelt wie unten beschrieben und setzt ein neues Passwort.
- **Schlüssel eingetragen** – Home Assistant meldet sich mit diesem Schlüssel an und prüft Seriennummer und Messwert. Das Passwort im Scooter bleibt unverändert, auch wenn die Anmeldung fehlschlägt. Ein Tastendruck ist nicht nötig, und andere Apps mit demselben Schlüssel behalten ihren Zugang.

Der Schlüssel besteht aus 32 Hexadezimalzeichen (16 Byte). Leerzeichen, Doppelpunkte und Bindestriche dazwischen werden ignoriert. Lehnt der Scooter den Schlüssel ab, kannst du ihn korrigieren oder das Feld leeren und neu koppeln. **Neu verbinden**, **Neu konfigurieren** und die erneute Anmeldung koppeln weiterhin immer neu.

### Neu koppeln

Home Assistant erzeugt bei jeder bestätigten Kopplung ein neues zufälliges 16-Byte-Passwort. Das gilt auch beim Wiederholen, bei **Neu verbinden**, bei **Neu konfigurieren** und bei erneuter Anmeldung. **Andere Apps können dadurch ihren Zugang verlieren.** Das Ändern der Abfrageintervalle unter **Konfigurieren → Abfragen und Akku** erfordert keine neue Kopplung.

Für einen bereits eingerichteten Scooter öffne **Einstellungen → Geräte & Dienste → ha-ninebot-x3 → Konfigurieren → Neu verbinden** und beginne bei Schritt 2. Abfrageintervalle, Entitäten und Verlauf bleiben erhalten. Der bisherige Schlüssel wird erst ersetzt, wenn die Anmeldung mit dem neuen geprüft ist.

1. Wähle deinen Scooter aus. Bei einem unbekannten BLE-Namen wählst du zusätzlich das Modell vom Typenschild. Home Assistant wählt das BLE-Protokoll automatisch anhand des Modellprofils aus. Bei bestehenden Einträgen bleibt die bereits bestätigte Protokollversion erhalten.
2. Prüfe die BLE-Adresse und die letzten vier Zeichen der Seriennummer. Bleibe neben dem eingeschalteten, stehenden Scooter und trenne andere Bluetooth-Apps.
3. Bei der Einrichtung kannst du die [Abfrageintervalle](#intervalle-und-ausfälle) in Sekunden einstellen. Bestätige die neue Kopplung in Home Assistant. Sobald das Display dich dazu auffordert, drücke die Taste am Scooter einmal innerhalb von 60 Sekunden.
4. Lass das Fenster offen. Home Assistant erzeugt pro Versuch genau ein neues Passwort. Solange der Scooter nicht reagiert, wiederholt es die Anfrage mit demselben Passwort alle zwei Sekunden. Sobald der Scooter auf die Taste wartet, sendet es nichts mehr. Insgesamt wartet es bis zu 60 Sekunden auf die Bestätigung. Drücke die Taste auch dann kein zweites Mal, wenn sich der Dialog zunächst nicht ändert.
5. Nach der Bestätigung verbindet sich Home Assistant erneut. Bleibt die Antwort aus, prüft Home Assistant über eine neue Verbindung, ob der Scooter das Passwort dieses Versuchs gespeichert hat. Bei ausdrücklicher Ablehnung endet der Versuch sofort. Erst nach erfolgreicher Anmeldung, passender Seriennummer und einem gültigen Messwert wird der Eintrag erstellt oder aktualisiert.

Ein abgebrochener Versuch kann den vorherigen Zugang bereits geändert haben. Bestätige für einen erneuten Versuch die Kopplung nochmals. Die Integration überschreibt die private temporäre Datei in `.storage` mit einem frischen Passwort, sobald sie die Seriennummer geprüft hat. Nach erfolgreicher Einrichtung entfernt sie die passende Zwischenkopie. Reguläre Messungen und automatische Wiederverbindungen verwenden das verifizierte Passwort.

Der Ablauf orientiert sich an der [AuthV2-Referenz und CLI](NOTICE.md). Am GT3 D wurden der Ablauf mit der CLI und die Identitätsprüfung mit der HA-Komponente über macOS erprobt. Die vollständige Kopplung in Home Assistant wurde mit simuliertem Funkgerät getestet. Weitere Profile und die Kopplung über einen physischen ESPHome-Proxy sind experimentell.

### Kopplung im Protokoll prüfen

Bei einem fehlgeschlagenen Versuch schreibt die Integration eine Zusammenfassung als Warnung. Öffne **Einstellungen → System → Protokolle → Home Assistant Core** und suche nach `Pairing attempt=`. Falls nötig, wähle im Menü **Unveränderte Protokolle anzeigen**. Die Nummer hinter `attempt` gilt für einen Versuch und beginnt nach einem Neustart wieder bei 1.

- `stage` zeigt den letzten Schritt, `error` und `cause` die Fehlerklassen. `elapsed_ms` enthält die Gesamtdauer, `durations_ms` die einzelnen Schritte in Millisekunden.
- `pending` zählt Antworten des Scooters, die noch auf die Bestätigung warten. `button_timeout` bedeutet, dass die abschließende Antwort fehlte. Daraus lässt sich nicht ableiten, ob die Taste gedrückt wurde.
- `refused` zählt Antworten während der Tastenbestätigung, die die Prüfung nicht bestehen, und nennt für die letzte den passenden Schlüssel. `refused=1:new_password/numbered` bedeutet, dass der Scooter bereits das Passwort dieses Versuchs verwendet. `replay` und `greeting` stehen für verspätete Antworten, `unknown` für einen unbekannten Schlüssel. `numbered` und `plain` geben an, ob der Rahmen einen Zähler trägt. Eine solche Antwort gilt nie als Bestätigung. Nach `button_unreadable` entscheidet die erneute Anmeldung.
- `link_loss=button_wait@5000ms` bedeutet beispielsweise, dass Bluetooth fünf Sekunden nach Beginn des Versuchs während der Tastenbestätigung eine Trennung gemeldet hat. `link_loss=login_auth@…` meldet entsprechend eine Trennung während der erneuten Anmeldung. `none` bedeutet nur, dass keine unerwartete Trennung gemeldet wurde.
- `confirmation` zeigt, ob die abschließende Kopplungsantwort eintraf (`received`), fehlte (`missing`) oder ablehnend war (`rejected`). Ein späterer Fehler beim Wiederverbinden wird getrennt davon in `result` gemeldet.
- `service_refreshes` zählt Verbindungen, bei denen der Bluetooth-Dienst des Scooters in der Geräteliste fehlte. Die Integration verwirft dann die gespeicherte Dienstliste und verbindet sich einmal neu, bevor sie etwas an den Scooter sendet. `fault=service_missing` bedeutet, dass der Dienst auch danach fehlte.
- `reconnect_lookups` zählt die Abfragen des Bluetooth-Caches beim Wiederverbinden. Danach folgen `login_connect` (Verbindung), `login_subscribe` (Benachrichtigungen), `login_greeting` (Begrüßung) und `login_auth` (Anmeldung). Mit `_check` endende Schritte prüfen die jeweilige Antwort. Ab `verify_identity` war die Anmeldung erfolgreich.
- `fault` nennt die Fehlerart mit einem festen Begriff: `validation_failed`, `unexpected_command`, `unexpected_reply`, `malformed_reply`, `incomplete_reply`, `no_reply` oder `rejected`. `validation_failed` bei `login_auth_check` passt zu einem nicht übernommenen Passwort, beweist es aber nicht. `login_reply=greeting` deutet auf eine verspätete Antwort auf die Begrüßung hin.
- `tx=[…,button_wait:29/29]` zählt die Wiederholungen der Passwortanfrage. Meldet der Scooter `stored_password=yes/yes` und bleibt bei Anfrage und Anmeldung stumm (`pair_password_kept`), gilt wahrscheinlich weiterhin sein bisheriges Passwort.
- `stored_password=no/yes` zeigt, ob der Scooter vor der Kopplung und beim Wiederverbinden laut eigener Angabe ein Passwort gespeichert hatte. Welches Passwort das ist, geht daraus nicht hervor.
- `connected_bluez` steht für den lokalen Adapter, `connected_proxy` für einen Bluetooth-Proxy.
- `write_limit` ist die größte Schreibgröße in Byte. Meldet Linux nur 20, gilt die Länge der längsten empfangenen Benachrichtigung. `tx=[set_pwd_send:1/2]` bedeutet einen Datenrahmen in zwei Schreibvorgängen. `rx=[button_wait:3/1/0/0]` bedeutet drei Benachrichtigungen, einen vollständigen Rahmen, keine Benachrichtigung mit verworfenen Bytes und keinen unvollständigen Rest. `0/0/0/0` heißt, dass in diesem Schritt nichts eintraf. Eine sehr schnelle Antwort kann noch unter `set_pwd_send` gezählt werden.

Für einzelne Schritte während der Kopplung kannst du vor dem Versuch unter **Entwicklerwerkzeuge → Aktionen** im YAML-Modus die [Protokollstufe ändern](https://www.home-assistant.io/integrations/logger/).

```yaml
action: logger.set_level
data:
  custom_components.ha_ninebot_x3.pairing_log: debug
```

Stelle danach auf dem gleichen Weg die bisherige Stufe wieder her (üblicherweise `warning`). Aktiviere nur diesen Logger. Er protokolliert weder Passwörter noch Seriennummern, Bluetooth-Adressen, Paketdaten oder Fehlermeldungen der Bibliotheken im Wortlaut. Teile bei Rückfragen nur die Zeilen des betreffenden Versuchs. Die Protokollierung selbst startet keine Kopplung.

## Installation

Vorausgesetzt werden Home Assistant Core ab **2026.12.0**, die Bluetooth-Integration mit mindestens einem verbindungsfähigen Adapter sowie ein Scooter, der die lokale Kopplung unterstützt. Getestet mit Home Assistant Core 2026.12.3 und Python 3.14. Es ist kein zusätzliches Python-Skript auf dem ESP erforderlich.

### Direkt aus dem Installationspaket

1. Lade den Quellcode über **Code → Download ZIP** herunter. Entpacke den Ordner `custom_components/ha_ninebot_x3` in den Ordner `custom_components` deines Home-Assistant-Konfigurationsverzeichnisses. Prüfe den Pfad `/config/custom_components/ha_ninebot_x3/manifest.json`.
2. Starte Home Assistant vollständig neu.
3. Schalte den Scooter ein und trenne andere aktive Bluetooth-Verbindungen zum Scooter. Öffne **Einstellungen → Geräte & Dienste**. Richte das entdeckte Gerät ein. Alternativ wähle **Integration hinzufügen → ha-ninebot-x3** und das Fahrzeug anhand der letzten vier Zeichen aus.
4. Folge dem [Kopplungsassistenten](#kopplungsassistent) und bestätige die Aufforderung am Scooter.
5. Prüfe nach der ersten Abfrage **Akkustand**, **Akkuspannung**, **Zellspannungsdifferenz** und den Zeitstempel der letzten erfolgreichen Abfrage. Unter **Konfigurieren → Abfragen und Akku** kannst du Intervalle und optionale Messungen anpassen.

Das Passwort wird wie andere Zugangsdaten im lokalen Konfigurationseintrag gespeichert. Beschränke den Zugriff auf `.storage` und schütze die Backups. Teile weder den Sitzungsexport noch Konfigurationseinträge in einem Issue. Die integrierte Diagnose enthält nur Statusdaten, Optionen und Feldnamen. **Konfigurieren → Neu verbinden** und **Neu konfigurieren** starten eine neue Kopplung.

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
| Zellen | Die Zellspannungen stammen aus einem Block. Home Assistant zeigt sie mit drei Nachkommastellen an, also in der Auflösung des Scooters von einem Millivolt. Zusammenfassungen erscheinen nur bei vollständig plausiblen 13 bzw. 20 Zellgruppen. Die Differenz zur Packspannung ist vorzeichenbehaftet. |
| Temperaturen | Acht BMS-Plätze, davon im Test sechs gültig. 4 und 8 lieferten 255 und sind voreingestellt deaktiviert. Die Temperatur des Steuergeräts kommt aus der VCU. |
| Fahrdaten | Kilometerstand, Geschwindigkeit, geschätzte Reichweite, Betriebs- und Fahrzeit folgen dem GT3-D-Profil. Die Reichweite schwankt auch im Stand. Rohwerte von Fahrt und Modi sind optional. |
| Leistung | Die Akkuleistung ist Spannung mal vorzeichenbehaftetem Strom. Um die geschätzte Ladeleistung und den Binärsensor für das Laden zu erhalten, während einer echten Ladung im Stand manuell aktualisieren und das gemessene Stromvorzeichen in den Optionen wählen. Erst oberhalb von 0,15 A in Laderichtung gilt Laden als aktiv. Bei Bewegung oder unbekannter Geschwindigkeit bleibt die Schätzung unverfügbar. Die Netzleistung des Ladegeräts ist damit nicht messbar. |
| Alterung | Zyklen, Tiefentladungen, Kapazität und Restkapazität werden nach Profil angezeigt. Restkapazität geteilt durch Bezugsgröße beschreibt den Ladestand. Für die Akkugesundheit (SOH) ist keine verifizierte Kennzahl bekannt. |
| Fehler und Wartung | Numerische Codes und Binärsensoren für Werte ungleich null. Beim lokalen Test erschien kurzzeitig 10, danach 0. Die Bedeutung ist ungeklärt. Der optionale Sensor „Fehlercode bei Verbindungsbeginn“ bewahrt die erste Ablesung der jeweiligen Sitzung. Bei fehlender Kontrollantwort bleibt der erste gültige Wert erhalten. |
| Diagnose | Die vollständige Abfrage umfasst 82 Feldnamen auf 81 unterschiedlichen Registerblöcken. VCU 0x31 hat zwei Namen. Im direkten Test reagierten 80 Blöcke. TFT 0x01 blieb ohne gültige Antwort. Hexwerte sind Rohdaten. Die Restladezeit ergab auch bei 0 A einen Wert und ist ungeprüft. |
| Zusatzakku | Die optionale Prüfung verlangt eine eigene plausible Batteriekennung und Spannung. Eine Firmwareangabe allein genügt nicht. Die 19 zusätzlichen Entitäten sind experimentell und wurden mit simulierten Antworten getestet. |

## Intervalle und Ausfälle

Stelle die Zeiten bei der Einrichtung oder später unter **Einstellungen → Geräte & Dienste → ha-ninebot-x3 → Konfigurieren → Abfragen und Akku** für jeden Scooter einzeln ein. Alle Angaben sind ganze Sekunden.

| Einstellung | Standard | Bereich | Verwendung |
| --- | ---: | ---: | --- |
| Abfrage im Stand | 600 s | 0–86.400 s | Keine Bewegung und höchstens 0,15 A Strombetrag |
| Abfrage bei Fahrt oder Stromfluss | 120 s | 1–86.400 s | Geschwindigkeit über 0 oder Strombetrag über 0,15 A |
| Mindestabstand für Diagnosen | 3.600 s | 1–86.400 s | Zusätzliche Daten bei der nächsten fälligen Abfrage |

Für einen festen Abstand von **45 Sekunden** gib bei beiden Abfrageintervallen **45** ein. Die Wartezeit beginnt nach Abschluss der letzten Messung. Die Verbindung und das Auslesen benötigen zusätzliche Zeit. Die letzte Messung bestimmt den nächsten Abstand. Kurze Intervalle erhöhen Stromverbrauch und Bluetooth-Auslastung.

- **0 Sekunden im Stand** deaktiviert die regelmäßige Abfrage im Stand. Beim Wiedererscheinen oder auf Knopfdruck wird erneut gelesen. Nach 15 Minuten gilt die Messung als veraltet, und nur die letzten Werte bleiben stehen (siehe unten). Ein Ladebeginn wird erst bei der nächsten Messung erkannt.
- Beim Start und über **Alle Messwerte aktualisieren** werden Diagnosen sofort mitgelesen. Zwischen den vollständigen Abfragen bleiben die zuletzt gelesenen Diagnosen erhalten. Das Aktivieren zusätzlicher Rohwert-Entitäten ändert den Leseplan nicht.
- Jede Sitzung endet nach dem Lesen. Unvollständige Messungen werden feldweise verworfen. Die Wartezeit steigt stufenweise von 30 Sekunden bis auf fünf Minuten. Bei eindeutig abgelehnter Anmeldung fordert Home Assistant zur erneuten Kopplung auf.
- **Letzte Werte ohne Verbindung** – Ist der Scooter außer Reichweite oder schlägt eine Abfrage fehl, zeigt Home Assistant weiterhin die zuletzt gelesenen Werte, auch nach einem Neustart. Wie alt sie sind, steht unter **Letzte erfolgreiche Abfrage**. Momentanwerte werden ohne aktuelle Messung unverfügbar: Geschwindigkeit, Strom, Leistung, Ladeleistung, Ladevorgang, Ladestatus, Restladezeit und Signalstärke. Die Werte liegen ohne Seriennummer und Passwort in `.storage` und werden mit dem Eintrag gelöscht.
- **In Bluetooth-Reichweite** zeigt den Zustand des HA-Bluetooth-Caches. Dieser kann dem tatsächlichen Empfang nachlaufen. Prüfe für Automationen zusätzlich **Aktuelle Messung verfügbar** und den Zeitpunkt der letzten erfolgreichen Messung.
