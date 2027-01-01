# ha-ninebot-x3 · Entitäten nach Modell

Die folgende Tabelle beschreibt das vollständige GT3-D-Profil. Alle Modelle aus der [Modellübersicht](README.md#models) sind getestet und funktionieren. Die Übersicht nennt auch, welche Werte sie liefern. MAX G3, F3 und ZT3 Pro haben laut Firmware dieselben Werte für Akku, Fahrt und Wartung. Die Tabelle gilt auch für sie, mit diesen Ausnahmen: Von den Rohwerten gibt es nur den Ladestatus, und die vorsichtige Restreichweite, die Display-Firmware und die BMS2-Firmware laut VCU fehlen. GT3 und GT3 Pro verwenden nur ausgewählte VCU- und BMS-Register und die Verbindungsdiagnose, E3 nur Akku und Verbindungsdiagnose. Beim GT3 Pro kommen die Zellgruppen 14 bis 20 mit den Schlüsseln `cell_14` bis `cell_20` aus BMS1 0xA0 hinzu. Alle sieben sind standardmäßig eingeschaltet. E3 und das allgemeine Profil stellen keine Zellspannungen bereit. Einen [Zusatzakku](#bei-erkanntem-zusatzakku) erkennt die Integration bei GT3 D, GT3, MAX G3 und F3.

Die Spalte „Aktiv“ bezeichnet die Voreinstellung bei der Einrichtung. Die stabilen Schlüssel sind der hintere Teil der Unique ID. Die sichtbaren Entity-IDs vergibt Home Assistant je nach Sprache und Gerätename. Noch nie gelesene Werte erscheinen als nicht verfügbar. Ohne Verbindung bleiben die [zuletzt gelesenen Werte](README.md#features) stehen, Momentanwerte wie Geschwindigkeit und Strom nicht. Hinweise zur Messgenauigkeit stehen [am Ende dieser Seite](#was-die-messwerte-bedeuten).

VCU steht für Fahrzeugsteuerung, BMS für Batteriemanagement. Basiswerte werden bei jeder erfolgreichen Abfrage gelesen. Die Spalte „Quelle“ kennzeichnet seltener gelesene Diagnosen mit „Detail“.

## Sensoren im Basisumfang

| Name | Einheit | Quelle | Aktiv | Schlüssel |
|---|---|---|---|---|
| Akkustand Fahrzeugsteuerung | % | VCU 0x55 | Ja | `vcu_rbattery` |
| Geschwindigkeit | km/h | VCU 0x57 | Ja | `vcu_rspeed` |
| Fehlercode | – | VCU 0x58 | Ja | `vcu_rerrorcode` |
| Warncode | – | VCU 0x59 | Ja | `vcu_rwarncode` |
| Fahrmodus (Code) | – | VCU 0x5A | Nein | `vcu_rgearmode` |
| Restreichweite | km | VCU 0x5F | Ja | `vcu_rleftmileage` |
| Kilometerstand | km | VCU 0x62 | Ja | `vcu_rmileage` |
| Betriebszeit | s | VCU 0x64 | Ja | `vcu_rruntime` |
| Fahrzeit | s | VCU 0x66 | Ja | `vcu_rridetime` |
| Strecke der Fahrt | km | VCU 0x68 | Ja | `vcu_rsinglemileage` |
| Fahrzeit der Fahrt | s | VCU 0x6A | Ja | `vcu_rsingleridetime` |
| Durchschnitt der Fahrt | km/h | VCU 0x6D | Ja | `vcu_raveragespeed` |
| Akkutemperatur laut Fahrzeugsteuerung | °C | VCU 0x6B | Ja | `vcu_rbodytemp` |
| Wartungscode | – | VCU 0x78 | Ja | `vcu_rmaintaincode` |
| Akkuspannung | V | BMS1 0x8C | Ja | `bms1_rbmsvolt` |
| Akkustrom | A | BMS1 0x8D | Ja | `bms1_rbmscur` |
| Akkustand | % | BMS1 0x8F | Ja | `bms1_rbmssoc` |
| Restkapazität | Ah | BMS1 0x5B | Ja | `bms1_rbmsrb` |
| Ladezyklen | – | BMS1 0x59 | Ja | `bms1_rbmscyclecountlt` |
| BMS-Zusatzdaten F9 (Rohwert) | – | BMS1 0xF9 | Nein | `bms1_rbmstmp3` |
| Akkukapazität | Ah | BMS1 0x13 | Ja | `bms1_rbmscapacity` |
| Zeit bis zur Ladegrenze | min | BMS1 0x94 | Nein | `bms1_rtimefull` |
| Ladestatus (Rohwert) | – | BMS1 0x92 | Nein | `bms1_rchargestatus` |
| VCU-Firmware | – | VCU 0x17 · Detail | Ja | `vcu_rctrlv` |
| MCU-Firmware | – | VCU 0x18 · Detail | Ja | `vcu_rmcuv` |
| BMS-Firmware laut VCU | – | VCU 0x19 · Detail | Ja | `vcu_rbmsv` |
| BMS2-Firmware laut VCU | – | VCU 0x1A · Detail | Nein | `vcu_rbms2v` |
| Aktivierungsdatum (Rohwert) | – | VCU 0x40 · Detail | Nein | `vcu_ractdate` |
| Fahrzeugstatus (Rohwert) | – | VCU 0xE7 · Detail | Nein | `vcu_rflag` |
| Motorstatus (Rohwert) | – | VCU 0xC6 · Detail | Nein | `vcu_rmcuflag` |
| Anzeigefunktionen 1 (Rohwert) | – | VCU 0x1B · Detail | Nein | `vcu_rfundisplaybool` |
| Anzeigefunktionen 2 (Rohwert) | – | VCU 0x30 · Detail | Nein | `vcu_rfundisplaybool2` |
| Anzeigefunktionen 3 (Rohwert) | – | VCU 0x31 · Detail | Nein | `vcu_rfundisplaybool3` |
| Anzeigefunktionen 4 (Rohwert) | – | VCU 0x32 · Detail | Nein | `vcu_rfundisplaybool4` |
| Anzeigefunktionen 5 (Rohwert) | – | VCU 0x33 · Detail | Nein | `vcu_rfundisplaybool5` |
| Fahrzeugflags (Rohwert) | – | VCU 0x1C · Detail | Nein | `vcu_rbool` |
| Funktionsflags 1 (Rohwert) | – | VCU 0x1D · Detail | Nein | `vcu_rfunbool` |
| Funktionsflags 2 (Rohwert) | – | VCU 0x1E · Detail | Nein | `vcu_rfunbool2` |
| Funktionsflags 3 (Rohwert) | – | VCU 0x1F · Detail | Nein | `vcu_rfunbool3` |
| Funktionsflags 4 (Rohwert) | – | VCU 0x2F · Detail | Nein | `vcu_rfunbool4` |
| Anfahrgeschwindigkeit (Rohwert) | – | VCU 0x42 · Detail | Nein | `vcu_rstartspeed` |
| Abschaltzeit (Rohwert) | – | VCU 0x49 · Detail | Nein | `vcu_rautoofftime` |
| Tastenbelegung (Rohwert) | – | VCU 0x4A · Detail | Nein | `vcu_rcustomkey` |
| Lichtmodus (Rohwert) | – | VCU 0x5B · Detail | Nein | `vcu_rledmode` |
| Projektionslicht (Rohwert) | – | VCU 0x5C · Detail | Nein | `vcu_rprojectionlightmode` |
| Rücklicht (Rohwert) | – | VCU 0x5D · Detail | Nein | `vcu_rtaillightmode` |
| Vorsichtige Restreichweite (80 %) | km | VCU 0x5E · Detail | Nein | `vcu_rprecisemileage` |
| Laufzeit aktuell (Rohwert) | – | VCU 0x69 · Detail | Nein | `vcu_rrunningtime` |
| Rekuperationsmodus (Rohwert) | – | VCU 0x70 · Detail | Nein | `vcu_readdecmode` |
| Ladebeginn (Rohwert) | – | VCU 0x4B · Detail | Nein | `vcu_rchargestarttime` |
| Ladeende (Rohwert) | – | VCU 0x4C · Detail | Nein | `vcu_rchargeendtime` |
| ED-Konfiguration (Rohwert) | – | VCU 0x47 · Detail | Nein | `vcu_rgeared` |
| ED-Untergrenze (Rohwert) | – | VCU 0x43 · Detail | Nein | `vcu_rgearedmin` |
| ED-Obergrenze (Rohwert) | – | VCU 0x45 · Detail | Nein | `vcu_rgearedmax` |
| SR-Konfiguration (Rohwert) | – | VCU 0x48 · Detail | Nein | `vcu_rgearsr` |
| SR-Untergrenze (Rohwert) | – | VCU 0x44 · Detail | Nein | `vcu_rgearsrmin` |
| SR-Obergrenze (Rohwert) | – | VCU 0x46 · Detail | Nein | `vcu_rgearsrmax` |
| Faltabschaltung (Rohwert) | – | VCU 0x31 · Detail | Nein | `vcu_rsupportfoldshutdown` |
| Verschlüsselungsstatus (Rohwert) | – | VCU 0xE8 · Detail | Nein | `vcu_rencryptionflag` |
| Alarmstufe (Rohwert) | – | VCU 0x74 · Detail | Nein | `vcu_ralarmlevel` |
| Straßenzustand (Rohwert) | – | VCU 0x75 · Detail | Nein | `vcu_rbumpyroad` |
| Lautstärke (Rohwert) | – | VCU 0x76 · Detail | Nein | `vcu_rvoicevolume` |
| Displaytasten (Rohwert) | – | VCU 0x2E · Detail | Nein | `vcu_rinstumentkey` |
| Sport-Konfiguration (Rohwert) | – | VCU 0x6E · Detail | Nein | `vcu_rsgear` |
| Drive-Konfiguration (Rohwert) | – | VCU 0x7A · Detail | Nein | `vcu_rdgear` |
| Eco-Konfiguration (Rohwert) | – | VCU 0x79 · Detail | Nein | `vcu_regear` |
| BMS-Firmware | – | BMS1 0x0E · Detail | Ja | `bms1_rbmsver` |
| Nennspannung | V | BMS1 0x11 · Detail | Nein | `bms1_rbmsnominalvoltage` |
| Ladegrenze | % | BMS1 0x82 · Detail | Ja | `bms1_rmaxpower` |
| Akkugesundheit | % | BMS1 0x8E · Detail | Ja | `bms1_rbmshealth` |
| BMS-Informationen (Rohwert) | – | BMS1 0xEA · Detail | Nein | `bms1_rbmsmoreinfolt` |
| Vollkapazität nach Alterung | Ah | BMS1 0x8A · Detail | Ja | `bms1_rbmsremaincapacitylt` |
| Fertigungsdatum (Rohwert) | – | BMS1 0x0A · Detail | Nein | `bms1_rbmsmanufacturedatelt` |
| Entladene Energie gesamt (unbestätigt) | Wh | BMS1 0xE3 · Detail | Nein | `bms1_rbmsenergythroughputlt` |
| Entladene Kapazität gesamt (unbestätigt) | Ah | BMS1 0xE1 · Detail | Nein | `bms1_rbmscapacitythroughputlt` |
| Tiefentladungen | – | BMS1 0x89 · Detail | Ja | `bms1_rbmsdeepdischargecountlt` |
| Extremnutzung (Rohwert) | – | BMS1 0xF5 · Detail | Nein | `bms1_rbmsextremeusetimelt` |
| Extremladung (Rohwert) | – | BMS1 0xF7 · Detail | Nein | `bms1_rbmsextremechargetimelt` |
| Bluetooth-Firmware | – | BLE 0x01 · Detail | Ja | `ble_rblev` |
| Bluetooth-Funktionen (Rohwert) | – | BLE 0x50 · Detail | Nein | `ble_rfunsupbool` |
| Find My Status (Rohwert) | – | BLE 0x1D · Detail | Nein | `ble_rfindmystatus` |
| Find My Aktivierung (Rohwert) | – | BLE 0x20 · Detail | Nein | `ble_rfindmyenable` |
| Display-Firmware | – | TFT 0x01 · Detail | Nein | `tft_rtftv` |
| Zellgruppe 01 | V | BMS1 0xA0 [1] | Ja | `cell_01` |
| Zellgruppe 02 | V | BMS1 0xA0 [2] | Ja | `cell_02` |
| Zellgruppe 03 | V | BMS1 0xA0 [3] | Ja | `cell_03` |
| Zellgruppe 04 | V | BMS1 0xA0 [4] | Ja | `cell_04` |
| Zellgruppe 05 | V | BMS1 0xA0 [5] | Ja | `cell_05` |
| Zellgruppe 06 | V | BMS1 0xA0 [6] | Ja | `cell_06` |
| Zellgruppe 07 | V | BMS1 0xA0 [7] | Ja | `cell_07` |
| Zellgruppe 08 | V | BMS1 0xA0 [8] | Ja | `cell_08` |
| Zellgruppe 09 | V | BMS1 0xA0 [9] | Ja | `cell_09` |
| Zellgruppe 10 | V | BMS1 0xA0 [10] | Ja | `cell_10` |
| Zellgruppe 11 | V | BMS1 0xA0 [11] | Ja | `cell_11` |
| Zellgruppe 12 | V | BMS1 0xA0 [12] | Ja | `cell_12` |
| Zellgruppe 13 | V | BMS1 0xA0 [13] | Ja | `cell_13` |
| Akkutemperatur 1 | °C | BMS1 0x96 [1] | Ja | `probe_1` |
| Akkutemperatur 2 | °C | BMS1 0x96 [2] | Ja | `probe_2` |
| Akkutemperatur 3 | °C | BMS1 0x96 [3] | Ja | `probe_3` |
| Akkutemperatur 4 | °C | BMS1 0x96 [4] | Falls vorhanden | `probe_4` |
| Akkutemperatur 5 | °C | BMS1 0x96 [5] | Ja | `probe_5` |
| Akkutemperatur 6 | °C | BMS1 0x96 [6] | Ja | `probe_6` |
| Akkutemperatur 7 | °C | BMS1 0x96 [7] | Ja | `probe_7` |
| Akkutemperatur 8 | °C | BMS1 0x96 [8] | Falls vorhanden | `probe_8` |
| Niedrigste Zellspannung | V | Berechnet | Ja | `cell_min` |
| Höchste Zellspannung | V | Berechnet | Ja | `cell_max` |
| Zellspannungsdifferenz | mV | Berechnet | Ja | `cell_delta` |
| Summe der Zellspannungen | V | Berechnet | Ja | `cell_sum` |
| Zellsumme minus Packspannung | mV | Berechnet | Ja | `cell_difference` |
| Niedrigste Akkutemperatur | °C | Berechnet | Ja | `temp_min` |
| Höchste Akkutemperatur | °C | Berechnet | Ja | `temp_max` |
| Akkuleistung | W | Berechnet | Ja | `bms1_power` |
| Fehlercode bei Verbindungsbeginn | – | VCU 0x58 · erste Antwort | Nein | `first_error_code` |
| Signalstärke | dBm | HA Bluetooth | Ja | `rssi` |
| Zuletzt per Bluetooth gesehen | – | HA Bluetooth | Ja | `last_seen` |
| Letzte erfolgreiche Abfrage | – | Letzte Messung | Ja | `last_success` |
| Fehlversuche in Folge | – | Fehlversuche in Folge | Ja | `failures` |
| Verbindungsstatus | – | Abfragezustand | Ja | `status` |

## Binärsensoren und Bedienelemente

| Name | Einheit | Quelle | Aktiv | Schlüssel |
|---|---|---|---|---|
| In Bluetooth-Reichweite | – | HA Bluetooth | Ja | `in_range` |
| Aktuelle Messung verfügbar | – | Abfragezustand | Ja | `last_poll_ok` |
| Fehlercode ungleich null | – | VCU 0x58 ≠ 0 | Ja | `fault` |
| Warnung | – | VCU 0x59 ≠ 0 | Ja | `warning` |
| Wartung erforderlich | – | VCU 0x78 ≠ 0 | Ja | `maintenance` |
| Lädt | – | BMS1 0x92 Bit 2, nur im Stand | Ja | `charging` |
| Entlädt | – | BMS1 0x92 Bit 1 | Ja | `discharging` |
| Akkuschutz | – | BMS1 0x92, eines der Bits 3–10 | Ja | `battery_protection` |
| Akku-Überspannung | – | BMS1 0x92 Bit 3 | Nein | `overvoltage` |
| Akku-Unterspannung | – | BMS1 0x92 Bit 4 | Nein | `undervoltage` |
| Überstrom beim Laden | – | BMS1 0x92 Bit 5 | Nein | `overcurrent_charging` |
| Überstrom beim Entladen | – | BMS1 0x92 Bit 6 | Nein | `overcurrent_discharging` |
| Zu heiß zum Laden | – | BMS1 0x92 Bit 7 | Nein | `too_hot_charging` |
| Zu kalt zum Laden | – | BMS1 0x92 Bit 8 | Nein | `too_cold_charging` |
| Zu heiß zum Entladen | – | BMS1 0x92 Bit 9 | Nein | `too_hot_discharging` |
| Zu kalt zum Entladen | – | BMS1 0x92 Bit 10 | Nein | `too_cold_discharging` |
| Alle Messwerte aktualisieren | – | Vollständige Abfrage | Ja | `refresh` |
| Ladegrenze einstellen | % | BMS1 0x82 · schreibt | Ja | `charge_limit` |
| Zusatzakku · Ladegrenze einstellen | % | BMS2 0x82 · schreibt | Falls Zusatzakku erkannt | `second_charge_limit` |

## Ladegrenze einstellen

GT3 D, MAX G3, F3 und ZT3 Pro lassen sich auf eine Ladegrenze von 80 bis 100 % einstellen. Andere Werte nimmt der Akku laut Firmware nicht an. Die Ladegrenze ist die einzige Einstellung, die die Integration am Scooter ändert. Abfragen lesen weiterhin nur.

- **Übertragung:** Der Scooter muss verbunden sein. Die Integration schreibt den Wert in den Hauptakku und liest ihn danach zurück. Erst dann zeigt Home Assistant ihn an. Ohne Bestätigung erscheint eine Fehlermeldung.
- **Wirkung:** Der Akku speichert die Grenze selbst und beendet das Laden dort, auch ohne Home Assistant. Bei 100 % ist die Begrenzung aus.
- **Änderung in einer anderen App:** Die Grenze wird mit den Diagnosewerten gelesen und erscheint deshalb verzögert.
- **Stand:** Am echten Scooter getestet. Die Ladegrenze funktioniert beim Hauptakku und beim Zusatzakku.
- **Zusatzakku:** Bei GT3 D, MAX G3 und F3 hat er eine eigene Einstellung. Sie erscheint, sobald er erkannt wurde, und ändert die Grenze des Hauptakkus nicht. Vor dem Schreiben muss sich der Zusatzakku melden und eine plausible Grenze liefern. Der Scooter leitet die Änderung an ihn weiter.

## Ladeleistung und geschätztes Laden

GT3 D, MAX G3, F3 und ZT3 Pro melden das Laden selbst. Dort ist die Ladeleistung immer vorhanden und „Lädt“ ersetzt die Schätzung. Bei GT3, GT3 Pro und anderen X3-Modellen erscheinen beide Entitäten erst nach Auswahl der Ladestromrichtung in den Optionen. Beim E3 gibt es sie nicht.

| Name | Einheit | Quelle | Aktiv | Schlüssel |
|---|---|---|---|---|
| Ladeleistung am Akku (geschätzt) | W | Spannung und Ladestrom | Ja | `charge_power` |
| Ladevorgang (geschätzt) | – | Strom und Geschwindigkeit | Ja | `charging` |

## Bei erkanntem Zusatzakku

Der externe 48-V-Akku von Segway wird bei GT3 D, GT3, MAX G3 und F3 automatisch erkannt. Das ist getestet und funktioniert. Eine Einstellung ist nicht nötig. Die Entitäten erscheinen, sobald der Akku zum ersten Mal antwortet.

- **Erkennung:** VCU 0x1C Bit 9 meldet laut Firmware von MAX G3 und F3, dass Nachrichten vom Zusatzakku ankommen. Dann genügt eine plausible Spannung vom BMS2. Ohne diese Meldung, zum Beispiel mit SHFW, fragt die Integration nur bei der vollständigen Abfrage nach und verlangt zusätzlich eine eigene Batteriekennung.
- **Abgesteckt:** Wird der Scooter ohne den Akku abgefragt, sind die Werte nicht verfügbar, bis er wieder angesteckt ist. Die Entitäten bleiben erhalten.
- **Diagnosedatei:** `second_battery_reported` ist die Meldung des Scooters. `second_battery_check` nennt das letzte Ergebnis: `found`, `no_answer`, `no_serial`, `no_voltage` oder `mirrored` (Antwort des Hauptakkus).

| Name | Einheit | Quelle | Aktiv | Schlüssel |
|---|---|---|---|---|
| Zusatzakku · Akkuspannung | V | BMS2 0x8C | Ja | `bms2_rbmsvolt` |
| Zusatzakku · Akkustrom | A | BMS2 0x8D | Ja | `bms2_rbmscur` |
| Zusatzakku · Akkustand | % | BMS2 0x8F | Ja | `bms2_rbmssoc` |
| Zusatzakku · Restkapazität | Ah | BMS2 0x5B | Ja | `bms2_rbmsrb` |
| Zusatzakku · Ladezyklen | – | BMS2 0x59 | Ja | `bms2_rbmscyclecountlt` |
| Zusatzakku · BMS-Zusatzdaten F9 (Rohwert) | – | BMS2 0xF9 | Nein | `bms2_rbmstmp3` |
| Zusatzakku · Akkukapazität | Ah | BMS2 0x13 | Ja | `bms2_rbmscapacity` |
| Zusatzakku · BMS-Firmware | – | BMS2 0x0E | Ja | `bms2_rbmsver` |
| Zusatzakku · Nennspannung | V | BMS2 0x11 | Nein | `bms2_rbmsnominalvoltage` |
| Zusatzakku · Ladegrenze | % | BMS2 0x82 | Ja | `bms2_rmaxpower` |
| Zusatzakku · Akkugesundheit | % | BMS2 0x8E | Ja | `bms2_rbmshealth` |
| Zusatzakku · BMS-Informationen (Rohwert) | – | BMS2 0xEA | Nein | `bms2_rbmsmoreinfolt` |
| Zusatzakku · Vollkapazität nach Alterung | Ah | BMS2 0x8A | Ja | `bms2_rbmsremaincapacitylt` |
| Zusatzakku · Fertigungsdatum (Rohwert) | – | BMS2 0x0A | Nein | `bms2_rbmsmanufacturedatelt` |
| Zusatzakku · Entladene Energie gesamt (unbestätigt) | Wh | BMS2 0xE3 | Nein | `bms2_rbmsenergythroughputlt` |
| Zusatzakku · Entladene Kapazität gesamt (unbestätigt) | Ah | BMS2 0xE1 | Nein | `bms2_rbmscapacitythroughputlt` |
| Zusatzakku · Tiefentladungen | – | BMS2 0x89 | Ja | `bms2_rbmsdeepdischargecountlt` |
| Zusatzakku · Extremnutzung (Rohwert) | – | BMS2 0xF5 | Nein | `bms2_rbmsextremeusetimelt` |
| Zusatzakku · Extremladung (Rohwert) | – | BMS2 0xF7 | Nein | `bms2_rbmsextremechargetimelt` |
| Zusatzakku Vollkapazität | Ah | BMS2 0x5A | Ja | `bms2_rbmscapacity2` |
| Zusatzakku Leistung | W | Berechnet | Ja | `bms2_power` |

## Nur mit der Firmware SHFW

Diese Werte liest die Integration bei GT3 D, GT3, GT3 Pro, MAX G3, F3 und ZT3 Pro und nur, wenn dort die alternative Firmware SHFW läuft. Mit der Originalfirmware legt Home Assistant diese Entitäten nicht an, auch nicht deaktiviert. Die Register stammen aus der Untersuchung von SHFW 5.0.1 Beta und sind noch an keinem Scooter geprüft.

| Name | Einheit | Quelle | Aktiv | Schlüssel |
|---|---|---|---|---|
| Motortemperatur | °C | MCU 0xEF | Falls SHFW erkannt | `shfw_motor_temperature` |
| Temperatur Motorsteuergerät | °C | MCU 0xF0 | Falls SHFW erkannt | `shfw_controller_temperature` |
| Leistungsreduzierung (heißer Motor) | % | MCU 0xF1 | Falls SHFW erkannt | `shfw_power_reduction` |
| Energie der Fahrt (netto) | Wh | VCU 0x4D | Falls SHFW erkannt | `shfw_trip_energy` |

- **Erkennung:** SHFW legt im Motorsteuergerät (MCU) ab 0xE4 den Text `cfw.sh` ab. Er steht in derselben Antwort wie die Temperaturen. Ohne diesen Text wird kein Wert übernommen. Gefragt wird nach den übrigen Messwerten, bei der vollständigen Abfrage und während der Fahrt, bei erkanntem SHFW immer. Bleibt die Antwort aus, dauert die Abfrage höchstens eine Sekunde länger.
- **Im Stand:** Das Motorsteuergerät schläft. Temperaturen und Energie bleiben dann auf dem letzten Wert stehen, die Leistungsreduzierung ist nicht verfügbar. Kurz nach dem Einschalten meldet SHFW für beide Temperaturen 25 °C.
- **Zurück zur Originalfirmware:** Fehlt der Text in einer Antwort, sind die Werte sofort nicht verfügbar. Nach drei Abfragen ohne SHFW entfernt die Integration die Entitäten. Eine Abfrage ohne Antwort zählt nur während der Fahrt.
- **Ausgeblendete Werte:** Der Wartungscode, „Wartung erforderlich“ und die vorsichtige Restreichweite (80 %) fehlen, solange SHFW erkannt ist. SHFW aktualisiert den Wartungscode laut Untersuchung nicht, und die vorsichtige Restreichweite beträgt dort nicht 80 %. Mit der Originalfirmware kommen die Entitäten zurück.
- **Energie der Fahrt:** Verbrauch minus Rückgewinnung, mindestens 0. Die Einheit ist wahrscheinlich, aber nicht bestätigt.

## Was die Messwerte bedeuten

Wo nichts anderes steht, stammen diese Beobachtungen vom GT3 D.

| Bereich | Auswertung |
|---|---|
| Hauptakku | Der Hauptsensor liest den BMS-Wert 0x8F. Der separate VCU-Wert 0x55 kann direkt nach dem Verbindungsaufbau abweichen. Die Integration liest bei mehr als fünf Prozentpunkten Abweichung oder bei einem Fehlercode nach zwei Sekunden erneut VCU-Akku, Reichweite und Fehlercode. |
| Zellen | Die Zellspannungen stammen aus einem Block. Home Assistant zeigt sie mit drei Nachkommastellen an, also in der Auflösung des Scooters von einem Millivolt. Zusammenfassungen erscheinen nur bei vollständig plausiblen 13 bzw. 20 Zellgruppen. Die Differenz zur Packspannung ist vorzeichenbehaftet. |
| Temperaturen | Acht BMS-Plätze, davon im Test sechs gültig. 4 und 8 lieferten 255, laut Akku-Firmware 4.1.6.8 sind sie immer leer. Home Assistant legt diese beiden Entitäten nur an, wenn der Scooter dort eine Temperatur misst. VCU 0x6B ist laut Firmware bei GT3 D, MAX G3, F3 und ZT3 Pro ebenfalls die Akkutemperatur. Bei den anderen Modellen ist das nicht belegt, dort heißt der Wert weiter „Temperatur Steuergerät“. Bei diesen vier Modellen werden auch Temperaturen unter null richtig gelesen. |
| Fahrdaten | Kilometerstand, Geschwindigkeit, geschätzte Reichweite, Betriebs- und Fahrzeit folgen dem GT3-D-Profil. Die Reichweite schwankt auch im Stand. Strecke, Fahrzeit und Durchschnitt der Fahrt zählt der Scooter selbst. Wann er sie zurücksetzt, ist nicht geklärt. Die vorsichtige Restreichweite ist laut Firmware genau 80 % der Restreichweite. Rohwerte der Modi sind optional. |
| Leistung | Die Akkuleistung ist Spannung mal vorzeichenbehaftetem Strom. Bei GT3 D, MAX G3, F3 und ZT3 Pro meldet der Akku Laden und Entladen selbst, eine Einstellung ist nicht nötig. Bremsen mit Rekuperation setzt dort ebenfalls das Ladebit, deshalb gilt Laden nur im Stand. Bei den anderen Modellen: Um die geschätzte Ladeleistung und den Binärsensor für das Laden zu erhalten, während einer echten Ladung im Stand manuell aktualisieren und das gemessene Stromvorzeichen in den Optionen wählen. Erst oberhalb von 0,15 A in Laderichtung gilt Laden als aktiv. Bei Bewegung oder unbekannter Geschwindigkeit bleibt die Schätzung unverfügbar. Die Netzleistung des Ladegeräts ist damit nicht messbar. |
| Alterung | Zyklen, Tiefentladungen, Kapazität und Restkapazität werden nach Profil angezeigt. Restkapazität geteilt durch Bezugsgröße beschreibt den Ladestand. Die Akkugesundheit berechnet der Akku nur aus den Ladezyklen, mindestens 80 %. Sie ist keine Messung. Die Vollkapazität nach Alterung ist die Akkukapazität mal diesem Wert. Die entladene Energie und Kapazität zählen nur das Entladen. Die Energie rechnet der Scooter mit der Nennspannung. Ihre Skalierung ist noch nicht durch eine Messung bestätigt. Liefert die Nennspannung keinen plausiblen Wert, bleibt die Energie leer. Ein Zähler für die geladene Energie wurde nicht gefunden. |
| Fehler und Wartung | Numerische Codes und Binärsensoren für Werte ungleich null. Beim lokalen Test erschien kurzzeitig 10, danach 0. Laut Firmware heißt 10, dass die Fahrzeugsteuerung keine Nachrichten vom Motorsteuergerät erhält. Der optionale Sensor „Fehlercode bei Verbindungsbeginn“ bewahrt die erste Ablesung der jeweiligen Sitzung. Bei fehlender Kontrollantwort bleibt der erste gültige Wert erhalten. |
| Diagnose | Die vollständige Abfrage umfasst 85 Feldnamen auf 84 unterschiedlichen Registerblöcken. VCU 0x31 hat zwei Namen. Im direkten Test reagierten 80 der damals 81 Blöcke. VCU 0x6D, BMS 0x11 und BMS 0x8E kamen danach dazu und waren in diesem Test nicht dabei. TFT 0x01 blieb ohne gültige Antwort. Hexwerte sind Rohdaten. Die Zeit bis zur Ladegrenze zählt laut Firmware bis zur eingestellten Ladegrenze, nicht bis 100 %. Ohne Ladevorgang ist sie nur eine alte Schätzung und bleibt deshalb leer. |
| Zusatzakku | [Automatisch erkannt](#bei-erkanntem-zusatzakku). Die Firmwareangabe in VCU 0x1A genügt nicht, weil sie nach dem Abstecken stehen bleibt. Erkennung und Ladegrenze sind am echten Scooter getestet. Dazu gehören 21 Sensoren und die eigene Ladegrenze, die es beim GT3 nicht gibt. |
