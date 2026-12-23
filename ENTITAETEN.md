# ha-ninebot-x3 · Entitäten nach Modell

Die folgende Tabelle beschreibt das vollständige GT3-D-Profil. [Die Modellübersicht](README.md#models) nennt die jeweiligen Teilmengen und den Teststand. Die Basismodelle verwenden nur ausgewählte VCU- und BMS-Register und die Verbindungsdiagnose. Beim GT3 Pro kommen die Zellgruppen 14 bis 20 mit den Schlüsseln `cell_14` bis `cell_20` aus BMS1 0xA0 hinzu. Alle sieben sind standardmäßig eingeschaltet. E3 und das allgemeine Profil stellen keine Zellspannungen bereit. Die Zusatzakkuprüfung ist auf das GT3-D-Profil beschränkt.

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
| Akkutemperatur laut Fahrzeugsteuerung | °C | VCU 0x6B | Ja | `vcu_rbodytemp` |
| Wartungscode | – | VCU 0x78 | Ja | `vcu_rmaintaincode` |
| Akkuspannung | V | BMS1 0x8C | Ja | `bms1_rbmsvolt` |
| Akkustrom | A | BMS1 0x8D | Ja | `bms1_rbmscur` |
| Akkustand | % | BMS1 0x8F | Ja | `bms1_rbmssoc` |
| Restkapazität | Ah | BMS1 0x5B | Ja | `bms1_rbmsrb` |
| Ladezyklen | – | BMS1 0x59 | Ja | `bms1_rbmscyclecountlt` |
| BMS-Zusatzdaten F9 (Rohwert) | – | BMS1 0xF9 | Nein | `bms1_rbmstmp3` |
| Akkukapazität | Ah | BMS1 0x13 | Ja | `bms1_rbmscapacity` |
| Restladezeit (ungeprüft) | min | BMS1 0x94 | Nein | `bms1_rtimefull` |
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
| Präzise Strecke (Rohwert) | – | VCU 0x5E · Detail | Nein | `vcu_rprecisemileage` |
| Einzelfahrt Strecke (Rohwert) | – | VCU 0x68 · Detail | Nein | `vcu_rsinglemileage` |
| Laufzeit aktuell (Rohwert) | – | VCU 0x69 · Detail | Nein | `vcu_rrunningtime` |
| Einzelfahrt Dauer (Rohwert) | – | VCU 0x6A · Detail | Nein | `vcu_rsingleridetime` |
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
| Leistungsgrenze (Rohwert) | – | BMS1 0x82 · Detail | Nein | `bms1_rmaxpower` |
| BMS-Informationen (Rohwert) | – | BMS1 0xEA · Detail | Nein | `bms1_rbmsmoreinfolt` |
| Verbleibende Kapazität 8A (Rohwert) | – | BMS1 0x8A · Detail | Nein | `bms1_rbmsremaincapacitylt` |
| Fertigungsdatum (Rohwert) | – | BMS1 0x0A · Detail | Nein | `bms1_rbmsmanufacturedatelt` |
| Energiedurchsatz (Rohwert) | – | BMS1 0xE3 · Detail | Nein | `bms1_rbmsenergythroughputlt` |
| Kapazitätsdurchsatz (Rohwert) | – | BMS1 0xE1 · Detail | Nein | `bms1_rbmscapacitythroughputlt` |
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
| Akkutemperatur 4 | °C | BMS1 0x96 [4] | Nein | `probe_4` |
| Akkutemperatur 5 | °C | BMS1 0x96 [5] | Ja | `probe_5` |
| Akkutemperatur 6 | °C | BMS1 0x96 [6] | Ja | `probe_6` |
| Akkutemperatur 7 | °C | BMS1 0x96 [7] | Ja | `probe_7` |
| Akkutemperatur 8 | °C | BMS1 0x96 [8] | Nein | `probe_8` |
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

## Binärsensoren und Schaltfläche

| Name | Einheit | Quelle | Aktiv | Schlüssel |
|---|---|---|---|---|
| In Bluetooth-Reichweite | – | HA Bluetooth | Ja | `in_range` |
| Aktuelle Messung verfügbar | – | Abfragezustand | Ja | `last_poll_ok` |
| Fehlercode ungleich null | – | VCU 0x58 ≠ 0 | Ja | `fault` |
| Warnung | – | VCU 0x59 ≠ 0 | Ja | `warning` |
| Wartung erforderlich | – | VCU 0x78 ≠ 0 | Ja | `maintenance` |
| Alle Messwerte aktualisieren | – | Vollständige Abfrage | Ja | `refresh` |

## Nach Auswahl der Ladestromrichtung

| Name | Einheit | Quelle | Aktiv | Schlüssel |
|---|---|---|---|---|
| Ladeleistung am Akku (geschätzt) | W | Spannung und Ladestrom | Ja | `charge_power` |
| Ladevorgang (geschätzt) | – | Strom und Geschwindigkeit | Ja | `charging` |

## Bei erkanntem Zusatzakku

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
| Zusatzakku · Leistungsgrenze (Rohwert) | – | BMS2 0x82 | Nein | `bms2_rmaxpower` |
| Zusatzakku · BMS-Informationen (Rohwert) | – | BMS2 0xEA | Nein | `bms2_rbmsmoreinfolt` |
| Zusatzakku · Verbleibende Kapazität 8A (Rohwert) | – | BMS2 0x8A | Nein | `bms2_rbmsremaincapacitylt` |
| Zusatzakku · Fertigungsdatum (Rohwert) | – | BMS2 0x0A | Nein | `bms2_rbmsmanufacturedatelt` |
| Zusatzakku · Energiedurchsatz (Rohwert) | – | BMS2 0xE3 | Nein | `bms2_rbmsenergythroughputlt` |
| Zusatzakku · Kapazitätsdurchsatz (Rohwert) | – | BMS2 0xE1 | Nein | `bms2_rbmscapacitythroughputlt` |
| Zusatzakku · Tiefentladungen | – | BMS2 0x89 | Ja | `bms2_rbmsdeepdischargecountlt` |
| Zusatzakku · Extremnutzung (Rohwert) | – | BMS2 0xF5 | Nein | `bms2_rbmsextremeusetimelt` |
| Zusatzakku · Extremladung (Rohwert) | – | BMS2 0xF7 | Nein | `bms2_rbmsextremechargetimelt` |
| Zusatzakku Vollkapazität | Ah | BMS2 0x5A | Ja | `bms2_rbmscapacity2` |
| Zusatzakku Leistung | W | Berechnet | Ja | `bms2_power` |

## Was die Messwerte bedeuten

Diese Beobachtungen beziehen sich auf das erprobte GT3-D-Profil.

| Bereich | Auswertung |
|---|---|
| Hauptakku | Der Hauptsensor liest den BMS-Wert 0x8F. Der separate VCU-Wert 0x55 kann direkt nach dem Verbindungsaufbau abweichen. Die Integration liest bei mehr als fünf Prozentpunkten Abweichung oder bei einem Fehlercode nach zwei Sekunden erneut VCU-Akku, Reichweite und Fehlercode. |
| Zellen | Die Zellspannungen stammen aus einem Block. Home Assistant zeigt sie mit drei Nachkommastellen an, also in der Auflösung des Scooters von einem Millivolt. Zusammenfassungen erscheinen nur bei vollständig plausiblen 13 bzw. 20 Zellgruppen. Die Differenz zur Packspannung ist vorzeichenbehaftet. |
| Temperaturen | Acht BMS-Plätze, davon im Test sechs gültig. 4 und 8 lieferten 255 und sind voreingestellt deaktiviert. VCU 0x6B ist laut Firmware des GT3 D ebenfalls die Akkutemperatur. Bei den anderen Modellen ist das nicht geprüft, dort heißt der Wert weiter „Temperatur Steuergerät“. Temperaturen unter null werden beim GT3 D richtig gelesen. |
| Fahrdaten | Kilometerstand, Geschwindigkeit, geschätzte Reichweite, Betriebs- und Fahrzeit folgen dem GT3-D-Profil. Die Reichweite schwankt auch im Stand. Rohwerte von Fahrt und Modi sind optional. |
| Leistung | Die Akkuleistung ist Spannung mal vorzeichenbehaftetem Strom. Um die geschätzte Ladeleistung und den Binärsensor für das Laden zu erhalten, während einer echten Ladung im Stand manuell aktualisieren und das gemessene Stromvorzeichen in den Optionen wählen. Erst oberhalb von 0,15 A in Laderichtung gilt Laden als aktiv. Bei Bewegung oder unbekannter Geschwindigkeit bleibt die Schätzung unverfügbar. Die Netzleistung des Ladegeräts ist damit nicht messbar. |
| Alterung | Zyklen, Tiefentladungen, Kapazität und Restkapazität werden nach Profil angezeigt. Restkapazität geteilt durch Bezugsgröße beschreibt den Ladestand. Für die Akkugesundheit (SOH) ist keine verifizierte Kennzahl bekannt. |
| Fehler und Wartung | Numerische Codes und Binärsensoren für Werte ungleich null. Beim lokalen Test erschien kurzzeitig 10, danach 0. Die Bedeutung ist ungeklärt. Der optionale Sensor „Fehlercode bei Verbindungsbeginn“ bewahrt die erste Ablesung der jeweiligen Sitzung. Bei fehlender Kontrollantwort bleibt der erste gültige Wert erhalten. |
| Diagnose | Die vollständige Abfrage umfasst 82 Feldnamen auf 81 unterschiedlichen Registerblöcken. VCU 0x31 hat zwei Namen. Im direkten Test reagierten 80 Blöcke. TFT 0x01 blieb ohne gültige Antwort. Hexwerte sind Rohdaten. Die Restladezeit ergab auch bei 0 A einen Wert und ist ungeprüft. |
| Zusatzakku | Die optionale Prüfung verlangt eine eigene plausible Batteriekennung und Spannung. Eine Firmwareangabe allein genügt nicht. Die 19 zusätzlichen Entitäten sind experimentell und wurden mit simulierten Antworten getestet. |
