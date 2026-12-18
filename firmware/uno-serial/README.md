# Arduino Uno over USB (protocol v0.1)

An Arduino Uno has no Wi-Fi, but it can still be a normal device in your home: it talks over its USB cable, and a small
bridge program on the service point (a Raspberry Pi) passes its messages on to the MQTT broker. The hub sees no difference
from a Wi-Fi board.

```mermaid
flowchart LR
  U[Arduino Uno + DHT11] -- "USB: one text line per message" --> S[serial_bridge.py: checks each line]
  S -- "housewise/v0/dev/uno-desk/..." --> B[(MQTT broker)]
  B -- "act/..." --> S
  S -- "act/turn_on null" --> U
```

| File | Job |
|---|---|
| `src/main.cpp`, `src/description.h` | The sketch: temperature and humidity (DHT11), the board's own LED, heartbeat |
| `bridge/serial_bridge.py` | The bridge: finds the board, checks every line against the board's own description, publishes it, passes commands back |
| `test/test_bridge.py` | 9 tests with a pretend board and a pretend broker, no cable needed |
| `deploy/housewise-serial.service` | Runs the bridge by itself on a Raspberry Pi |
| `deploy/install_pi.sh` | Puts the bridge on a Raspberry Pi that already runs the broker, with the board's own login; the first lines say how |

## Build it

| | You need |
|---|---|
| Board | Arduino Uno R3 or a copy, with its USB cable |
| Sensor | DHT11 module (3 wires) |

| DHT11 module | Uno |
|---|---|
| + (VCC) | 5V |
| − (GND) | GND |
| signal (S, OUT) | pin 2 |

Everything runs on 5 V from the USB cable. Never connect mains voltage.

1. `pio run -t upload` (PlatformIO; set the board's name in `platformio.ini`, `HW_ID`).
2. On the computer or Pi that has the cable: `pip install -r bridge/requirements.txt`
3. `HW_MQTT_USER=uno-desk HW_MQTT_PASS=... python bridge/serial_bridge.py --mqtt housewise-hub.local`

No broker yet? Look at the lines yourself: `pio device monitor`, then type `hello` and press Enter.

## The lines

115200 baud, UTF-8, one message per line: the topic after `housewise/v0/dev/{device}/`, a space, the JSON value.

| Line | From → to | Means |
|---|---|---|
| `desc {...}` | board → bridge | The description, with `{{href}}` left open; the bridge fills in the broker's address |
| `prop/temperature 21.5` · `prop/on true` | board → bridge | A value |
| `hb {"uptime_s":61,"fw":"0.1.0"}` | board → bridge | Heartbeat |
| `event/error {"message":"..."}` | board → bridge | Something is wrong |
| `hello` | bridge → board | Send the description and all values again |
| `act/turn_on null` | bridge → board | Do this; the answer is the new value |

## What happens when a part stops

| Part | What you see |
|---|---|
| The cable is pulled | `avail` becomes `"offline"`; plug it in again and it is back, nothing to set up |
| The board hangs | `"offline"` after 3 missed heartbeats; the bridge keeps asking `hello` |
| The bridge or the Pi stops | The broker says `"offline"` (the last will) |
| The broker restarts | The bridge connects again and sends the newest values once more |
| Noise, or a value the description does not allow | The line is dropped and counted, never passed on |
| The sensor's wire is loose | One clear error message; the LED and the heartbeat keep working |

New firmware goes over the cable (`pio run -t upload`), not through the hub: an Uno has no room for two copies of its
program, so it could not go back after a bad update.
