# Housewise device protocol v0.1 (draft)

How a device talks to its service point (the hub) over MQTT. Each device publishes a **device
description**: a [W3C WoT Thing Description 1.1](https://www.w3.org/TR/wot-thing-description11/)
that uses the [WoT MQTT binding](https://w3c.github.io/wot-binding-templates/bindings/protocols/mqtt/index.html)
(the binding is still a W3C work in progress). The description says what the device has (properties),
what it can do (actions) and where each one lives (MQTT topics).

```mermaid
flowchart LR
  D[Device: ESP32, or the Uno through a serial bridge] -- "desc, avail, prop, event, hb, ota/status" --> B[(MQTT broker on the service point)]
  B -- "act, ota" --> D
  B <--> H[Hub: checks every command against the description]
```

## Topics

Every topic starts with `housewise/v0/dev/{device}/`. `{device}` is the device id: 3–32 characters,
`a-z`, `0-9` and `-`, e.g. `porch-light`. `v0` is the protocol's major version.

| Topic (after the prefix) | From → to | Payload (JSON) | Retain | QoS | Schema |
|---|---|---|---|---|---|
| `desc` | device → hub | Device description | yes | 1 | [description](schemas/description.schema.json) |
| `avail` | device → hub | `"online"` or `"offline"` (the last will) | yes | 1 | [avail](schemas/avail.schema.json) |
| `prop/{property}` | device → hub | The value, e.g. `true` or `21.5` | yes | 1 | The property in the description |
| `act/{action}` | hub → device | The action's input, or `null` | no | 1 | The action's `input` in the description |
| `event/error` | device → hub | `{"message", "action"?, "code"?}` | no | 1 | [error](schemas/error.schema.json) |
| `event/{event}` | device → hub | The event's data | no | 1 | The event's `data` in the description |
| `hb` | device → hub | Heartbeat: uptime, firmware, signal, free memory, round trip to the broker (`rtt_ms`, optional) | no | 0, or 1 to measure `rtt_ms` | [heartbeat](schemas/heartbeat.schema.json) |
| `ota` | hub → device | OTA request: version, URL, SHA-256, size | no | 1 | [ota-request](schemas/ota-request.schema.json) |
| `ota/status` | device → hub | OTA progress, failure or roll-back | no | 1 | [ota-status](schemas/ota-status.schema.json) |

The description is the schema for its own device: the hub checks each `prop` value and each `act`
input against it, so a device never needs a new schema file.

## Rules

| Rule | Why |
|---|---|
| Properties are read-only; every change goes through an action | The hub can check every change, and the AI is never in the live control loop |
| Each action states `"housewise:risky": true` or `false`; heat, locks, doors and anything on mains are `true` | The hub asks the user before it sends a risky action |
| The hub sends `ota` only after the user's OK for that device | No firmware reaches a device without its owner's OK |
| The device checks the SHA-256 before it switches to new firmware; on a mismatch it reports `failed` and keeps the old firmware | A broken download never bricks a device |
| New firmware must prove itself: after its first boot it reconnects to the broker and sends a heartbeat within 120 s, and only then marks itself valid; if it crashes, loses power or cannot reach the broker first, the board boots the old firmware again by itself ([ESP-IDF app rollback](https://docs.espressif.com/projects/esp-idf/en/stable/esp32s3/api-reference/system/ota.html), `CONFIG_BOOTLOADER_APP_ROLLBACK_ENABLE`) and reports `rolled-back` | A firmware that starts but does not work undoes itself, with no one at the board |
| The hub updates one device first and waits until it reports `done` and has sent heartbeats with the new version for 10 minutes; only then does it offer the update to the next device of the same kind | One bad build reaches one device, not the whole home |
| Each device logs in with its own MQTT username and password, over TLS | One leaked password exposes one device, not the home |
| The broker lets a device publish only to its own `desc`, `avail`, `prop/+`, `event/+`, `hb`, `ota/status`, and subscribe only to its own `act/+` and `ota` | A device can't speak for another device |
| Heartbeat every `housewise:heartbeat_s` seconds (default 60); battery devices send one on each wake | The hub can tell "quiet" from "gone" |
| `ts` (Unix seconds) is optional; the hub timestamps on arrival | The home works offline, where a device may not know the time |

## Start-up

```mermaid
sequenceDiagram
  participant D as Device
  participant B as Broker
  D->>B: CONNECT (TLS, own login, last will: avail = "offline", retained)
  D->>B: avail = "online" (retained)
  D->>B: desc (retained)
  D->>B: prop/... current values (retained)
  D->>B: SUBSCRIBE act/+ and ota
  loop every heartbeat_s
    D->>B: hb
  end
```

## Device description

A valid WoT Thing Description 1.1, plus these rules ([full schema](schemas/description.schema.json)):

| Field | Value |
|---|---|
| `@context` | `["https://www.w3.org/2022/wot/td/v1.1", {"mqv": "https://w3c.github.io/wot-binding-templates/ontology/mqtt#", "housewise": "https://housewise.dev/ns#"}]` |
| `id` | `urn:housewise:dev:{device}` |
| `housewise:protocol` | `"0.1"` |
| `housewise:hardware`, `housewise:firmware` | Board name; firmware version (`1.2.3`) |
| `housewise:heartbeat_s` | Optional; seconds between heartbeats |
| `properties.*` | `type` boolean, integer, number or string; `readOnly: true`, `observable: true`; one form with `mqv:filter` = its `prop/` topic and `mqv:retain: true` |
| `actions.*` | `housewise:risky`; optional `input`; one form with `op: "invokeaction"` and `mqv:topic` = its `act/` topic |
| `events.error` | Required for every device |
| Form `href` | The broker only, e.g. `mqtts://housewise-hub.local:8883`; the topic goes in `mqv:topic` or `mqv:filter`, as the binding says |

Examples: [porch light](examples/porch-light.json), [temperature sensor](examples/living-room-temp.json),
[door sensor](examples/front-door.json).

## A board with no network

A board without Wi-Fi (an Arduino Uno) can join through a serial bridge on the service point. The board sends the same
messages as text lines over USB, `<topic after the prefix> <JSON>`; the bridge checks them, owns the MQTT login and the last
will, and passes checked `act/` commands back. The hub sees a normal device. Details and code:
[`firmware/uno-serial/`](../firmware/uno-serial/).

## Check it

```
pip install -r protocol/tools/requirements.txt
python protocol/tools/validate.py --wot
```

It checks the three examples against the schemas and against W3C's
[TD 1.1 JSON Schema](https://www.w3.org/2022/wot/td-schema/v1.1) (`--wot` downloads it), and checks
that 17 broken messages in [tests/must-fail.json](tests/must-fail.json) are all caught.

## Not in v0.1

- Writable properties (changes go through actions for now)
- Service point topics and the bridge to the cloud broker
- Signed firmware (only the SHA-256 check for now)
- Discovery beyond the retained `desc` topic; a Home Assistant bridge comes later
