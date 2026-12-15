# Housewise sample firmware (ESP32-S3)

A first device for the [Housewise protocol v0.1](../protocol/README.md): an ESP32-S3 board that reports its chip
temperature, has an LED the hub can switch, and takes firmware updates over the air from the hub, with a way back.
Built for the Waveshare ESP32-S3-Zero (its on-board RGB LED is on GPIO 21); no wiring needed.

| What | How |
|---|---|
| Talks to the hub | MQTT, its own login, a last will (`avail` = `"offline"`); TLS when `HW_MQTT_CA` is set |
| Says what it is | A WoT Thing Description on `desc` ([template](src/description.h)): property `temperature` (the chip's own sensor, reads warmer than the room), property `on`, actions `turn_on`, `turn_off`, `toggle` (none risky), event `error` |
| Heartbeat | `hb` every 60 s: uptime, firmware version, Wi-Fi signal, free memory |
| OTA update | The hub sends `ota` (version, URL, SHA-256, size). The board downloads it, checks the SHA-256 **before** it switches (a mismatch keeps the old build and reports `failed`), then reboots |
| Way back | A new build marks itself valid only after it reaches the broker and sends a heartbeat within 120 s. If it crashes, loses power or never gets there, the bootloader starts the old build again ([ESP-IDF app rollback](https://docs.espressif.com/projects/esp-idf/en/v4.4.7/esp32s3/api-reference/system/ota.html#app-rollback), on in the ESP32 Arduino core 2.0.17 for the ESP32-S3), and the old build reports `rolled-back` |
| Libraries | Only what ships with the ESP32 Arduino core: ESP-IDF's MQTT client and cJSON, mbedTLS, `Update`, `HTTPClient` |

## Build and flash

1. Install [PlatformIO Core](https://docs.platformio.org/en/latest/core/installation/index.html) (6.x).
2. Copy `include/config.example.h` to `include/config.h` and fill it in: Wi-Fi, the hub's address, this device's
   id and MQTT login. `config.h` is git-ignored; never commit it.
3. Plug the board in by USB and run `pio run -e esp32-s3-zero -t upload`, then `pio device monitor` for the log.
   If the board is not found, hold BOOT while you plug it in.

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
| The description and every message kind match `protocol/schemas` | No | `python firmware/test/check_description.py` |
| End to end: description, LED commands, a good OTA (0.2.0), a bad checksum, and a build that never connects rolling back by itself | Yes, on the hub's network | `pio run -e ota-good -e ota-never-connects`, then `python firmware/tools/ota_test.py --device <id>` |

The two `ota-*` builds in [platformio.ini](platformio.ini) exist only for that test: `ota-never-connects` never starts
MQTT, so it can never prove itself and must roll back. Never put them on a device in a real home.

## Not yet

- Room temperature from a real sensor (AM2320 or DHT11); the chip sensor is only a first value.
- Signed firmware (protocol v0.1 checks the SHA-256 only).
