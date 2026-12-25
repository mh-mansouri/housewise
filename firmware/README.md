# Housewise sample firmware (ESP32-S3)

A first device for the [Housewise protocol v0.1](../protocol/README.md): an ESP32-S3 board that reports its chip
temperature, has an LED the hub can switch, and takes firmware updates over the air from the hub, with a way back.
Built for the Waveshare ESP32-S3-Zero (its on-board RGB LED is on GPIO 21); no wiring needed.

| What | How |
|---|---|
| Talks to the hub | MQTT, its own login, a last will (`avail` = `"offline"`); TLS when `HW_MQTT_CA` is set |
| Says what it is | A WoT Thing Description on `desc` ([template](src/description.h)): property `temperature` (the chip's own sensor, reads warmer than the room), property `on`, actions `turn_on`, `turn_off`, `toggle` (none risky), event `error` |
| Heartbeat | `hb` every 60 s: uptime, firmware version, Wi-Fi signal, free memory, and the board check's round trip: each heartbeat goes out with QoS 1, the broker's PUBACK times it, the next heartbeat reports it as `rtt_ms` (from 0.4.0) |
| OTA update | The hub sends `ota` (version, URL, SHA-256, size). The board downloads it, checks the SHA-256 **before** it switches (a mismatch keeps the old build and reports `failed`), then reboots |
| Way back | A new build marks itself valid only after it reaches the broker and sends a heartbeat within 120 s. If it crashes, loses power or never gets there, the bootloader starts the old build again ([ESP-IDF app rollback](https://docs.espressif.com/projects/esp-idf/en/v4.4.7/esp32s3/api-reference/system/ota.html#app-rollback), on in the ESP32 Arduino core 2.0.17 for the ESP32-S3), and the old build reports `rolled-back` |
| Libraries | Only what ships with the ESP32 Arduino core: ESP-IDF's MQTT client and cJSON, mbedTLS, `Update`, `HTTPClient` |

## Build and flash

1. Install [PlatformIO Core](https://docs.platformio.org/en/latest/core/installation/index.html) (6.x).
2. Copy `include/config.example.h` to `include/config.h` and fill it in: Wi-Fi, the hub's address, this device's
   id and MQTT login. `config.h` is git-ignored; never commit it.
3. Plug the board in by USB and run `pio run -e esp32-s3-zero -t upload`, then `pio device monitor` for the log.
   If the board is not found, hold BOOT while you plug it in.

## Door sensor

The same firmware with a magnet contact (reed switch) on the door; the hub gets one more value, `open`. A contact that
is **closed while the magnet is near** (often sold as "NC"), two wires, no resistor, only the board's own 3.3 V:

| Contact | Board |
|---|---|
| One wire (either one) | GPIO 4 |
| The other wire | GND |

1. Give the board its own id, title and broker login in `include/config.h`, e.g. `front-door`, "Front door".
2. Flash it: `pio run -e door-sensor -t upload`. Another pin: change `HW_DOOR_PIN` in [platformio.ini](platformio.ini).
3. Move the magnet to and from the contact: `open` turns `false` and `true`.

The pin uses the chip's own pull-up, so an open door, a loose plug and a cut wire all read as "open", never as "shut".
A new state must hold for 50 ms before it is sent, because a contact chatters when it moves. It shows a door's state; it
is not a burglar alarm.

On the broker the device logs in with its device id as user name, and the ACL lets it use only its own topics:

```
pattern write housewise/v0/dev/%u/desc
pattern write housewise/v0/dev/%u/avail
pattern write housewise/v0/dev/%u/prop/+
pattern write housewise/v0/dev/%u/event/+
pattern write housewise/v0/dev/%u/hb
pattern write housewise/v0/dev/%u/ota/status
pattern read housewise/v0/dev/%u/act/+
pattern read housewise/v0/dev/%u/ota
```

## Tests

| Test | Board needed | Command |
|---|---|---|
| The description (with and without the door) and every message kind match `protocol/schemas` | No | `python firmware/test/check_description.py` |
| End to end: description, LED commands, a good OTA (0.2.0), a bad checksum, and a build that never connects rolling back by itself | Yes, on the hub's network | `pio run -e ota-good -e ota-never-connects`, then `python firmware/tools/ota_test.py --device <id>` |

`door-pretend` in [platformio.ini](platformio.ini) is the door sensor with nothing wired to it: the pin's own pull-down and
pull-up play a door that moves every 10 s, so the way from the pin to the hub can be tried on any board.

The two `ota-*` builds in [platformio.ini](platformio.ini) exist only for that test: `ota-never-connects` never starts
MQTT, so it can never prove itself and must roll back. Never put them on a device in a real home.

## Not yet

- Room temperature from a real sensor (AM2320 or DHT11); the chip sensor is only a first value.
- Signed firmware (protocol v0.1 checks the SHA-256 only).
