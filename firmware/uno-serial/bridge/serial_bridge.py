"""Serial bridge: lets a board with no network (an Arduino Uno on a USB cable) join the home as a normal device.

    python serial_bridge.py --mqtt housewise-hub.local                    # finds the board by itself
    python serial_bridge.py --mqtt localhost:1883 --port /dev/ttyACM0     # or name the port

The board sends text lines, "<topic after the device's prefix> <JSON>". The bridge checks every line against the board's
own description (protocol/tools/validate.py) and publishes it under housewise/v0/dev/<id>/, and it passes checked act/
commands back to the board. For the hub there is no difference from a Wi-Fi device: the same description, values,
heartbeats, and "offline" when the cable is out. Plain code, no AI, no internet.

One bridge per board. The broker login is the board's own, from the environment (HW_MQTT_USER, HW_MQTT_PASS), never from
the command line, where the process list would show it.
"""
import argparse
import importlib.util
import json
import os
import sys
import threading
import time
from pathlib import Path

PROTOCOL = Path(os.environ.get("HOUSEWISE_PROTOCOL", Path(__file__).resolve().parents[3] / "protocol"))
_spec = importlib.util.spec_from_file_location("housewise_protocol_validate", PROTOCOL / "tools" / "validate.py")
validate = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(validate)

BAUD = 115200
HELLO_S = 3            # ask again until the board has sent its description
RETRY_S = 3            # wait before opening the port again
MAX_LINE = 8192        # the description is the longest line (about 3 KB)
# USB ids of the Uno and its usual copies: Arduino (2341, 2A03), CH340 (1A86), FTDI (0403), CP210x (10C4)
USB_IDS = {0x2341, 0x2A03, 0x1A86, 0x0403, 0x10C4}


def log(text):
    print(text, flush=True)


def find_port():
    """The first serial port that looks like an Arduino; None when no board is plugged in."""
    from serial.tools import list_ports
    return next((p.device for p in sorted(list_ports.comports(), key=lambda p: p.device) if p.vid in USB_IDS), None)


class Bridge:
    """Between one open serial port and one MQTT client. Both are passed in, so the tests need no board and no broker."""

    def __init__(self, make_client, href, clock=time.monotonic):
        self.make_client = make_client    # (device id) -> a paho client with its login set, not connected yet
        self.href = href                  # the broker's address as the description names it
        self.clock = clock
        self.port = None
        self.client = None
        self.desc = None
        self.dev = None
        self.kept = {}                    # the retained topics' last values, sent again after the broker was away
        self.heard = clock()
        self.online = False
        self.refused = 0                  # lines and commands that failed the check
        self.lock = threading.Lock()

    # ---- board -> broker -------------------------------------------------------------------
    def line(self, raw):
        """One line from the board. Anything that is not a valid message is counted and dropped."""
        text = raw.decode("utf-8", "replace").strip()
        if not text:
            return
        rest, _, body = text.partition(" ")
        try:
            payload = json.loads(body.replace("{{href}}", self.href) if rest == "desc" else body)
        except ValueError:
            self.refused += 1             # half a line after a reset, or noise
            return
        if rest == "desc":
            return self.described(payload)
        if self.desc is None:
            return                        # values before the description can't be checked: hello asks for both
        topic = self.topic(rest)
        if rest.startswith("act/") or rest == "ota" or validate.check_message(self.desc, topic, payload):
            self.refused += 1
            log("not passed on, it does not fit the description: %s" % text[:120])
            return
        self.heard = self.clock()
        self.set_online(True)
        self.publish(rest, payload)

    def described(self, desc):
        errors = validate.check_description(desc)
        if errors:
            self.refused += 1
            log("the board's description is not valid: %s" % "; ".join(errors[:3]))
            return
        dev = validate.device_id(desc)
        if self.dev and dev != self.dev:  # another board on the same cable: leave as the old one first
            self.leave()
        self.heard = self.clock()
        self.desc, self.dev = desc, dev
        if self.client is None:
            self.join()
        self.set_online(True)
        self.publish("desc", desc)

    # ---- broker -> board -------------------------------------------------------------------
    def message(self, client, userdata, msg):
        prefix = self.topic("")
        if not msg.topic.startswith(prefix) or self.desc is None:
            return
        rest = msg.topic[len(prefix):]
        try:
            payload = json.loads(msg.payload.decode("utf-8")) if msg.payload else None
        except (ValueError, UnicodeDecodeError):
            payload = ValueError
        if rest == "ota":                 # an Uno gets new firmware over its cable, not through the hub
            if isinstance(payload, dict) and isinstance(payload.get("id"), str):
                self.publish("ota/status", {"id": payload["id"], "state": "failed", "error": "This board is updated over its USB cable"})
            return
        if payload is ValueError or validate.check_message(self.desc, msg.topic, payload):
            self.refused += 1
            log("command refused, it does not fit the description: %s" % rest)
            return
        try:
            self.port.write(("%s %s\n" % (rest, json.dumps(payload, separators=(",", ":")))).encode("utf-8"))
        except Exception:                 # the cable was just pulled: the read loop sees it too and says offline
            self.publish("event/error", {"message": "The board is not connected, the command was not done"})

    # ---- the MQTT side -----------------------------------------------------------------------
    def topic(self, rest):
        return "housewise/v0/dev/%s/%s" % (self.dev, rest)

    def join(self):
        self.client = self.make_client(self.dev)
        self.client.will_set(self.topic("avail"), json.dumps("offline"), qos=1, retain=True)
        self.client.on_connect = self.connected
        self.client.on_message = self.message
        self.client.start()
        log("joined as %s" % self.dev)

    def connected(self, client, userdata, flags, reason_code, properties=None):
        if getattr(reason_code, "is_failure", False):
            return log("the broker refused the login: %s" % reason_code)
        client.subscribe([(self.topic("act/+"), 1), (self.topic("ota"), 1)])
        with self.lock:
            kept = dict(self.kept)
        for rest, payload in kept.items():   # the last will may have said "offline" while the broker was away
            self.send(rest, payload, True)

    def publish(self, rest, payload):
        retain = rest in ("desc", "avail") or rest.startswith("prop/")
        if retain:
            with self.lock:
                self.kept[rest] = payload
        self.send(rest, payload, retain)

    def send(self, rest, payload, retain):
        if self.client is not None and self.client.is_connected():   # a heartbeat for later is worth nothing; kept values go out on connect
            self.client.publish(self.topic(rest), json.dumps(payload), qos=0 if rest == "hb" else 1, retain=retain)

    def set_online(self, online):
        if online != self.online and self.dev:
            self.online = online
            self.publish("avail", "online" if online else "offline")
            log("%s is %s" % (self.dev, "online" if online else "offline"))

    def leave(self):
        self.set_online(False)
        if self.client is not None:
            self.client.stop()
        self.client, self.desc, self.dev, self.kept = None, None, None, {}

    # ---- the serial side ---------------------------------------------------------------------
    def quiet_for(self):
        return self.clock() - self.heard

    def run(self, port):
        """Read one open port until it fails. A board that stays quiet for 3 heartbeats counts as offline."""
        self.port, asked, buffer = port, None, b""
        self.heard = self.clock()
        while True:
            data = port.read(max(1, port.in_waiting))   # what there is, at once; waits for the first byte up to the port's timeout
            *lines, buffer = (buffer + data).split(b"\n")
            for raw in lines:
                self.line(raw)
            if len(buffer) > MAX_LINE:
                buffer = b""
            limit = 3 * (self.desc or {}).get("housewise:heartbeat_s", 60)
            if self.online and self.quiet_for() > limit:
                self.set_online(False)
            if (not self.online) and (asked is None or self.clock() - asked >= HELLO_S):
                asked = self.clock()
                port.write(b"hello\n")


def main():
    p = argparse.ArgumentParser(description="Joins a board on a USB cable to the home's MQTT broker")
    p.add_argument("--mqtt", default="localhost:1883", help="the home's broker, HOST or HOST:PORT")
    p.add_argument("--port", help="serial port (default: the first Arduino found)")
    a = p.parse_args()
    import paho.mqtt.client as mqtt
    import serial
    host, _, mqtt_port = a.mqtt.partition(":")
    mqtt_port = int(mqtt_port or 1883)

    class Client(mqtt.Client):
        def start(self):
            self.connect_async(host, mqtt_port, keepalive=30)
            self.loop_start()

        def stop(self):
            time.sleep(0.5)                # let "offline" go out
            self.disconnect()
            self.loop_stop()

    def make_client(dev):
        client = Client(mqtt.CallbackAPIVersion.VERSION2, client_id="housewise-serial-" + dev)
        client.reconnect_delay_set(1, 30)
        if os.environ.get("HW_MQTT_USER"):
            client.username_pw_set(os.environ["HW_MQTT_USER"], os.environ.get("HW_MQTT_PASS"))
        return client

    bridge, said = Bridge(make_client, "mqtt://%s:%d" % (host, mqtt_port)), None
    try:
        while True:
            name = a.port or find_port()
            try:
                if not name:
                    raise OSError("no board found on USB")
                with serial.Serial(name, BAUD, timeout=0.5, write_timeout=2) as port:
                    log("reading %s" % name)
                    said = None
                    bridge.run(port)
            except (OSError, serial.SerialException) as e:     # unplugged, busy or not there yet
                bridge.set_online(False)
                if str(e) != said:
                    said = str(e)
                    log("waiting for the board: %s" % said)
                time.sleep(RETRY_S)
    except KeyboardInterrupt:
        bridge.leave()
        return 0


if __name__ == "__main__":
    sys.exit(main())
