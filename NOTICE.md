# Quellen und Lizenzhinweise

Die Home-Assistant-Komponente steht unter der MIT-Lizenz. Es gibt keine Verbindung zum Hersteller.

- [BobMcGlobus/ha-ninebot](https://github.com/BobMcGlobus/ha-ninebot) war Ausgangspunkt für die Untersuchung der Home-Assistant-Architektur.
- [trycom-3008/segway-monitor](https://github.com/trycom-3008/segway-monitor) diente als Quelle für das GT3-D-Profil, die Registerzuordnung und das Namensmuster 03SDG. Der lokale Test ergänzte die Variante 03SDH, die 13 Zellgruppen und den Vergleich der BMS-Firmwareanzeige. Die Registerliste enthält auch Felder, deren Bedeutung am konkreten Fahrzeug noch offen ist.
- [scootscoot](https://github.com/andyshinn/scootscoot) übernimmt den BLE-Transport und die Gen2-Anmeldung als separat installierte Python-Abhängigkeit. Siehe auch [scootscoot-ha](https://github.com/andyshinn/scootscoot-ha).
- [Protokolldokumentation](https://nootnooot.codeberg.page/segway-ninebot-ble/) und [CLI](https://codeberg.org/NootNooot/segway-ninebot-ble-cli) von NootNooot dienten als Referenz für Gen2 und das lokale Passwortformat. Die CLI wird zur Laufzeit nicht benötigt.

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
