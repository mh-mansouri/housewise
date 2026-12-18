"""The Uno's description and the serial bridge, checked on a PC: a pretend board, a pretend broker, no cable.

    pip install -r firmware/uno-serial/bridge/requirements.txt pytest
    python -m pytest -q firmware/uno-serial/test
"""
import json
import re
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "bridge"))
import serial_bridge as sb  # noqa: E402

BASE = "housewise/v0/dev/uno-desk/"


def describe(dev="uno-desk"):
    """The line the sketch sends (send_description in main.cpp): one line, {{href}} still open."""
    text = (HERE.parent / "src" / "description.h").read_text(encoding="utf-8")
    t = re.sub(r"\n *", "", re.search(r'R"JSON\((.*)\)JSON"', text, re.S).group(1))
    for k, v in {"id": dev, "title": "Uno on the desk", "firmware": "0.1.0", "heartbeat_s": "30"}.items():
        t = t.replace("{{%s}}" % k, v)
    return ("desc " + t).encode("utf-8")


class Board:
    """Plays the sketch: says what its test tells it to say, and keeps what it was told."""
    in_waiting = 0

    def __init__(self):
        self.out, self.got, self.led, self.unplugged = [describe(), b"prop/on false", b'hb {"uptime_s":1,"fw":"0.1.0"}'], [], False, False

    def read(self, n):
        if not self.out:
            raise OSError("end of the test" if not self.unplugged else "unplugged")
        return self.out.pop(0) + b"\r\n"

    def write(self, data):
        if self.unplugged:
            raise OSError("unplugged")
        self.got.append(data)


class Client:
    def __init__(self, dev):
        self.dev, self.up, self.sent, self.will, self.subs = dev, False, [], None, []

    def will_set(self, topic, payload, qos, retain):
        self.will = (topic, payload, retain)

    def start(self):
        self.up = True
        self.on_connect(self, None, {}, SimpleNamespace(is_failure=False))

    def stop(self):
        self.up = False

    def is_connected(self):
        return self.up

    def subscribe(self, subs):
        self.subs = [t for t, _ in subs]

    def publish(self, topic, payload, qos, retain):
        self.sent.append((topic, json.loads(payload), qos, retain))

    def last(self, rest):
        return next((p for t, p, _, _ in reversed(self.sent) if t == BASE + rest), None)


@pytest.fixture
def home():
    h = SimpleNamespace(now=0.0, clients=[], board=Board())

    def make(dev):
        h.clients.append(Client(dev))
        return h.clients[-1]

    h.bridge = sb.Bridge(make, "mqtt://localhost:1883", clock=lambda: h.now)

    def run(*lines):
        h.board.out += lines
        with pytest.raises(OSError):
            h.bridge.run(h.board)
        return h.clients[-1] if h.clients else None

    h.run = run
    h.command = lambda rest, payload: h.bridge.message(None, None, SimpleNamespace(topic=BASE + rest, payload=json.dumps(payload).encode()))
    return h


def test_the_board_joins_like_any_device(home):
    c = home.run(b"prop/temperature 21.5", b"prop/humidity 40")
    desc = c.last("desc")
    assert sb.validate.check_description(desc) == [] and "{{" not in json.dumps(desc)
    assert c.last("avail") == "online" and c.last("prop/on") is False and c.last("prop/temperature") == 21.5
    assert c.last("hb") == {"uptime_s": 1, "fw": "0.1.0"}
    assert c.will == (BASE + "avail", '"offline"', True) and c.subs == [BASE + "act/+", BASE + "ota"]
    kept = {t[len(BASE):]: r for t, _, _, r in c.sent}
    assert kept["desc"] and kept["avail"] and kept["prop/on"] and not kept["hb"]


def test_every_message_fits_the_open_protocol(home):
    c = home.run(b"prop/temperature 21.5", b"prop/humidity 40", b'event/error {"message":"Check its 3 wires.","code":"sensor_lost"}')
    for topic, payload, _, _ in c.sent:
        assert sb.validate.check_message(c.last("desc"), topic, payload) == [], topic


def test_a_command_reaches_the_board_only_if_it_fits(home):
    home.run()
    home.board.got.clear()
    home.command("act/turn_on", None)
    home.command("act/open_the_door", None)        # not in the description
    home.command("act/turn_on", {"level": 3})      # takes no input
    assert home.board.got == [b"act/turn_on null\n"] and home.bridge.refused == 2


def test_noise_and_wrong_values_are_not_passed_on(home):
    c = home.run(b"\xff\xfe\x00garbage", b"prop/temperature", b"prop/temperature 900", b'prop/on "yes"', b"prop/unknown 1",
                 b"act/turn_on null", b"prop/temperature 22.0")
    assert [p for t, p, _, _ in c.sent if t.endswith("temperature")] == [22.0]
    assert c.last("prop/on") is False and home.bridge.refused == 6


def test_unplugged_says_offline_and_a_command_gets_an_answer(home):
    c = home.run()
    home.board.unplugged = True
    home.bridge.set_online(False)                  # what main() does when the port fails
    home.command("act/turn_on", None)
    assert c.last("avail") == "offline" and "not connected" in c.last("event/error")["message"]
    home.board = Board()                           # plugged in again: same device, same MQTT client
    home.run()
    assert len(home.clients) == 1 and c.last("avail") == "online"


def test_a_quiet_board_goes_offline_and_is_asked_again(home):
    c = home.run()
    home.board.got.clear()

    class Quiet:
        turns = in_waiting = 0

        def read(self, n):
            self.turns += 1
            home.now += 10
            if self.turns > 12:
                raise OSError("end of the test")
            return b""

        write = home.board.write
    with pytest.raises(OSError):
        home.bridge.run(Quiet())
    assert c.last("avail") == "offline" and home.board.got[0] == b"hello\n"      # after 3 x 30 s


def test_kept_values_go_out_again_when_the_broker_is_back(home):
    c = home.run(b"prop/temperature 21.5")
    c.up = False
    home.board.out = [b"prop/temperature 23.0", b'hb {"uptime_s":90,"fw":"0.1.0"}']
    home.run()
    assert c.last("prop/temperature") == 21.5      # nothing sent while away
    c.sent.clear()
    c.start()
    assert c.last("prop/temperature") == 23.0 and c.last("avail") == "online" and c.last("hb") is None


def test_another_board_on_the_cable_is_another_device(home):
    first = home.run()
    home.run(describe("uno-shelf"), b"prop/on true")
    assert first.last("avail") == "offline" and not first.up
    assert home.clients[-1].dev == "uno-shelf" and home.clients[-1].sent[-1][:2] == ("housewise/v0/dev/uno-shelf/prop/on", True)


def test_new_firmware_over_the_air_is_refused_politely(home):
    c = home.run()
    home.command("ota", {"id": "ota-0001", "version": "0.2.0", "url": "http://x/fw.bin", "sha256": "0" * 64, "size": 1})
    assert c.last("ota/status")["state"] == "failed"
    assert sb.validate.check_message(c.last("desc"), BASE + "ota/status", c.last("ota/status")) == []
