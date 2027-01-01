# ha-ninebot-x3

Home Assistant integration for **third-generation Segway and Ninebot scooters**. It reads battery, ride and diagnostic data locally over Bluetooth and sets the charge limit, without the Segway cloud.

[![Open in HACS](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=TheKareem&repository=ha-ninebot-x3&category=integration)

## Features

- **Battery:** charge level, voltage, current, power, capacity, temperatures and individual cell voltages
- **Vehicle:** speed, estimated range, odometer, riding time, error and warning codes
- **Adjustable charge limit** from 80 to 100 % on the GT3 D, MAX G3, F3 and ZT3 Pro. The scooter stores the limit and stops charging there, even without Home Assistant. It must be connected when you change it.
- **External battery:** Segway's 48 V battery is detected automatically on the GT3 D, GT3, MAX G3 and F3, with its own sensors. On the GT3 D, MAX G3 and F3 it also has its own charge limit. Detection and both charge limits are tested and work.
- **Setup in Home Assistant:** scooters are discovered automatically and paired with one button press. You can also keep using an existing BLE key.
- **Last readings stay visible** while the scooter is disconnected, even after a restart. Momentary values such as speed and current become unavailable.
- **Adjustable polling intervals** for each scooter and a button to refresh right away
- **Dashboard card** with a picture of your scooter
- **More values with SHFW** (experimental, not yet tested on a scooter): motor and controller temperature, power reduction and trip energy on the GT3 D, GT3, GT3 Pro, MAX G3, F3 and ZT3 Pro. These sensors only appear if the scooter runs this custom firmware.
- **Longer range** with ESPHome Bluetooth proxies

The available values depend on the model. See the [full entity list](ENTITAETEN.md) (in German).

## Models

All models in this table are tested and work.

| Model | Cell voltages | Available values |
|---|---:|---|
| GT3 D | 13 | All, including raw values |
| MAX G3 / G3 Plus | 13 | Battery, ride and maintenance |
| F3 / F3 Pro | 13 | Battery, ride and maintenance |
| ZT3 Pro | 13 | Battery, ride and maintenance |
| GT3 | 13 | Basic battery and ride values |
| GT3 Pro | 20 | Basic battery and ride values |
| E3 / E3 Pro | – | Battery and connection data only |

For the E3, you choose the model yourself during setup. Other X3 scooters can be set up as **Ninebot X3** with basic values.

## Installation

You need Home Assistant **2026.12.0** or later and a Bluetooth adapter or active Bluetooth proxy within range of the scooter.

1. Open the repository in HACS with the button above. Or go to **HACS → ⋮ → Custom repositories** and add `https://github.com/TheKareem/ha-ninebot-x3` as an **Integration**.
2. Download **ha-ninebot-x3** and restart Home Assistant.

Without HACS, copy the folder `custom_components/ha_ninebot_x3` to `/config/custom_components/` and restart Home Assistant.

## Pair your scooter

1. Turn the scooter on, park it near the adapter or proxy and disconnect other Bluetooth apps.
2. Open **Settings → Devices & services** and set up the discovered scooter. If it isn't listed, choose **Add integration → ha-ninebot-x3**.
3. Leave the **BLE key** field blank and confirm the pairing. Press the button on the scooter **once** when its display prompts you. You have 60 seconds.

> [!IMPORTANT]
> Every pairing sets a new BLE password, so other apps may lose access. If you enter your existing BLE key instead (32 hexadecimal characters), the password stays unchanged and you don't need to press the button.

If the connection stops working later, pair the scooter again under **Configure → Reconnect**. Your settings and history are kept.

## Dashboard card

Open a dashboard, choose **Edit → Add card** and search for **Ninebot X3 scooter**. If the card is missing after installing or updating, wait until Home Assistant has finished starting and reload the page. In the phone app, close the app completely and open it again.

The card shows the battery level and temperature on a picture of the scooter, with [SHFW](#features) also the motor temperature, and the signal symbol shows whether it is in range and how strong the signal is. With several scooters you choose one on the card first, or set it in the card's settings. There you also choose which values appear below the picture, how many and in which order.

The GT3, MAX G3, F3 and ZT3 Pro have their own picture, which is the same for all their versions. Other models show a simple outline. While Segway's external battery is attached, the GT3, MAX G3 and F3 are shown with it and its charge level.

## Polling intervals

Change these under **Configure → Polling and battery**. Short intervals increase battery use.

| Setting | Default |
|---|---:|
| Poll while parked | 600 s (0 = off) |
| Poll while moving or drawing current | 120 s |
| Minimum interval for diagnostics | 3,600 s |

## ESPHome Bluetooth proxy

The proxy must allow active connections ([example file](examples/esphome-bluetooth-proxy.yaml)):

```yaml
esp32_ble_tracker:

bluetooth_proxy:
  active: true
  cache_services: true
  connection_slots: 3
```

## Help

- **Scooter not found:** Turn it on right next to the adapter or proxy and choose **Search again**. It only appears once Home Assistant receives its complete Bluetooth name.
- **Pairing fails:** Search for `Pairing attempt=` under **Settings → System → Logs** and add that line to an [issue](https://github.com/TheKareem/ha-ninebot-x3/issues). It contains neither the password nor the serial number.
- **Wrong or missing values:** Add the scooter's diagnostics file to your issue. Open **Settings → Devices & services → ha-ninebot-x3** and choose **Download diagnostics** from the scooter's menu. It contains firmware versions, charging, trip and energy readings, but neither the password nor the serial number or Bluetooth address.
- **Protect your credentials:** The BLE password is stored locally in `.storage`. Don't share those files or your backups.

This project is available under the [MIT license](LICENSE) and is not affiliated with Segway or Ninebot. [Sources and license notices](NOTICE.md)
