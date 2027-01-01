# Quellen und Lizenzhinweise

Die Home-Assistant-Komponente steht unter der MIT-Lizenz. Es gibt keine Verbindung zum Hersteller.

- [BobMcGlobus/ha-ninebot](https://github.com/BobMcGlobus/ha-ninebot) war Ausgangspunkt für die Untersuchung der Home-Assistant-Architektur.
- [trycom-3008/segway-monitor](https://github.com/trycom-3008/segway-monitor) diente als Quelle für das GT3-D-Profil, die Registerzuordnung und das Namensmuster 03SDG. Der lokale Test ergänzte die Variante 03SDH, die 13 Zellgruppen und den Vergleich der BMS-Firmwareanzeige. Die Registerliste enthält auch Felder, deren Bedeutung am konkreten Fahrzeug noch offen ist.
- [scootscoot](https://github.com/andyshinn/scootscoot) übernimmt den BLE-Transport und die Anmeldung mit Gen2 oder Gen3 als separat installierte Python-Abhängigkeit. Siehe auch [scootscoot-ha](https://github.com/andyshinn/scootscoot-ha).
- [Protokolldokumentation](https://nootnooot.codeberg.page/segway-ninebot-ble/) und [CLI](https://codeberg.org/NootNooot/segway-ninebot-ble-cli) von NootNooot dienten als Referenz für Gen2 und das lokale Passwortformat. Die CLI wird zur Laufzeit nicht benötigt.

- Die Scooter-Zeichnungen der Dashboard-Karte sind eigene Vektorgrafiken. Produktfotos oder Logos des Herstellers sind nicht enthalten.

## Modellquellen

- Die [EU-Erklärungen für GT3](https://assets.segway-cdn.com/EU-DoC/Multi-language-EU-DoC/GT3-EU-DOC.pdf), [GT3 Pro](https://assets.segway-cdn.com/EU-DoC/Multi-language-EU-DoC/GT3-Pro-EU-DOC.pdf), [F3 und F3 Pro](https://assets.segway-cdn.com/EU-DoC/Multi-language-EU-DoC/F3-F3-Pro-EU-DOC.pdf), [ZT3 Pro](https://assets.segway-cdn.com/EU-DoC/Multi-language-EU-DoC/ZT3-Pro-E-D-I-EU-DOC.pdf) und [MAX G3](https://boardshop.no/media/multicase/documents/segway/coc_max_g3-d.pdf) liefern die Präfixe der Seriennummern. Ob ein Fahrzeug sie über BLE ausstrahlt, hängt von seiner Firmware ab.
- Die Zuordnung von Modulen orientiert sich an [boards.json der BLE-CLI](https://codeberg.org/NootNooot/segway-ninebot-ble-cli/src/branch/main/boards.json). Die verkürzten Abfragepläne verwenden die gemeinsamen Register aus dem GT3-D-Katalog. Weitere Anhaltspunkte sind die [F3- und MAX-G3-Erfahrungen](https://github.com/BobMcGlobus/ha-ninebot#model-support) und das [GT3-Pro-Profil](https://github.com/andyshinn/scootscoot/blob/main/src/scootscoot/profiles/gt3_pro.py). Welche Modelle mit dieser Integration getestet sind, steht in der [README](README.md#models).

## Lizenzhinweis für die Registerquelle

```text
MIT License

Copyright (c) 2026 trycom-3008

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```
