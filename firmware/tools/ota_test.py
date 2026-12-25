"""End-to-end test of a board running this firmware: description, LED commands, a good OTA update, a bad checksum,
and the roll-back of a build that never reaches the broker (decision 0007). Every message the board sends is checked
against protocol/schemas.

    pip install "paho-mqtt>=2" -r protocol/tools/requirements.txt
    pio run -e ota-good -e ota-never-connects          (in firmware/)
    python firmware/tools/ota_test.py --device desk-light

Needs a login that may command devices (the dev hub's `bench` user) in firmware/tools/bench.env (git-ignored):
HW_BROKER, HW_BENCH_USER, HW_BENCH_PASS, HW_SSH (the hub's ssh login). The firmware files are served from the hub (scp + a temporary
`python3 -m http.server` over ssh), because the board reaches the hub but maybe not this PC.
Takes about 6 minutes. Exit code 0 = all steps pass.
"""
import argparse
import hashlib
import json
import os
import queue
import socket
import subprocess
import sys
import time
from pathlib import Path

import paho.mqtt.client as mqtt

HERE = Path(__file__).resolve().parent
FW = HERE.parent
sys.path.insert(0, str(FW.parent / "protocol" / "tools"))
import validate  # noqa: E402

PORT = 8080


def env():
    vals = dict(os.environ)
    f = HERE / "bench.env"
    if f.exists():
        for line in f.read_text(encoding="utf-8").splitlines():
            k, _, v = line.partition("=")
            vals.setdefault(k.strip(), v.strip())
    return vals


class Bench:
    def __init__(self, broker, user, password, dev):
        self.base = "housewise/v0/dev/%s/" % dev
        self.q, self.desc, self.problems = queue.Queue(), None, []
        self.c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="bench-%d" % os.getpid())
        self.c.username_pw_set(user, password)
        self.c.on_message = self.on_message
        self.c.connect(broker, 1883, 30)
        self.c.subscribe(self.base + "#", qos=1)
        self.c.loop_start()

    def on_message(self, _c, _u, m):
        rest = m.topic[len(self.base):]
        try:
            payload = json.loads(m.payload.decode("utf-8")) if m.payload else None
        except ValueError:
            self.problems.append("%s: not JSON: %r" % (rest, m.payload[:80]))
            return
        if rest == "desc":
            self.desc = payload
        if rest.startswith("act/") or rest == "ota":  # our own commands come back to us
            return
        if self.desc is not None:
            self.problems += validate.check_message(self.desc, m.topic, payload)
        self.q.put((rest, payload))

    def send(self, sub, payload):
        self.c.publish(self.base + sub, json.dumps(payload), qos=1)

    def wait(self, test, secs, what):
        end = time.monotonic() + secs
        while time.monotonic() < end:
            try:
                rest, payload = self.q.get(timeout=max(0.1, end - time.monotonic()))
            except queue.Empty:
                break
            if test(rest, payload):
                return payload
        raise AssertionError("no %s within %d s" % (what, secs))


def serve_on_hub(ssh, bins):
    """Copies each build to the hub as <name>.bin and serves them; returns (base URL, the server process)."""
    host = ssh.split("@")[-1]
    subprocess.run(["ssh", ssh, "mkdir -p /tmp/hw-fw"], check=True)
    for name, path in bins.items():
        subprocess.run(["scp", "-q", str(path), "%s:/tmp/hw-fw/%s.bin" % (ssh, name)], check=True)
    stop_on_hub(ssh)  # a server left from an earlier run would hold the port and drop every download
    # Its log goes nowhere: once this ssh line closes, a log written to it fails and cuts the download (-5).
    proc = subprocess.Popen(["ssh", ssh, "cd /tmp/hw-fw && echo $$ > server.pid && "
                             "exec timeout 900 python3 -m http.server %d >/dev/null 2>&1" % PORT],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(2)
    return "http://%s:%d" % (socket.gethostbyname(host), PORT), proc


def stop_on_hub(ssh):
    """Ends the file server started by serve_on_hub, by its own PID (never by name)."""
    subprocess.run(["ssh", ssh, "f=/tmp/hw-fw/server.pid; [ -f $f ] && kill $(cat $f) 2>/dev/null; rm -f $f; true"])


def ota_request(oid, version, url, data, sha=None, device=None):
    """`device`: refuse an image built for another board. The id comes from include/config.h at build time, so a
    build made with the wrong config.h would take over that other board's name and login (seen 25 Dec 2026)."""
    if device and ('"%s"' % device).encode() not in data and device.encode() + b"\0" not in data:
        raise SystemExit("this image is not built for %s (wrong include/config.h?): not sent" % device)
    return {"id": oid, "version": version, "url": url, "size": len(data),
            "sha256": sha or hashlib.sha256(data).hexdigest()}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--device", default="desk-light")
    ap.add_argument("--ssh", help="user and host of the hub, to serve the firmware files (default: HW_SSH)")
    a = ap.parse_args()
    e = env()
    a.ssh = a.ssh or e.get("HW_SSH")
    if not a.ssh:
        sys.exit("give --ssh, or HW_SSH in firmware/tools/bench.env")
    bins = {name: FW / ".pio" / "build" / name / "firmware.bin" for name in ("ota-good", "ota-never-connects")}
    missing = [str(p) for p in bins.values() if not p.exists()]
    if missing:
        sys.exit("build first: pio run -e ota-good -e ota-never-connects (missing %s)" % ", ".join(missing))
    b = Bench(e["HW_BROKER"], e["HW_BENCH_USER"], e["HW_BENCH_PASS"], a.device)
    results = []

    def step(name, fn):
        t0 = time.monotonic()
        try:
            fn()
            results.append(("ok  ", name, time.monotonic() - t0, ""))
        except AssertionError as err:
            results.append(("FAIL", name, time.monotonic() - t0, str(err)))
        print("%s %-34s %5.1f s %s" % results[-1], flush=True)

    def online():
        b.wait(lambda r, p: r == "hb", 75, "heartbeat")
        assert b.desc, "no description (retained desc)"
        start = b.desc["housewise:firmware"]
        print("     board runs %s" % start)

    def led():
        for act, want in (("turn_on", True), ("toggle", False), ("turn_on", True), ("turn_off", False)):
            b.send("act/" + act, None)
            b.wait(lambda r, p: r == "prop/on" and p is want, 5, "prop/on = %s after %s" % (want, act))
        b.send("act/blink", None)
        b.wait(lambda r, p: r == "event/error" and p.get("code") == "unknown_action", 5, "unknown_action error")

    url, server = serve_on_hub(a.ssh, bins)
    good, bad = bins["ota-good"].read_bytes(), bins["ota-never-connects"].read_bytes()

    def ota_good():
        b.send("ota", ota_request("t041-good", "0.2.0", url + "/ota-good.bin", good, device=a.device))
        for state in ("downloading", "verifying", "rebooting"):
            b.wait(lambda r, p: r == "ota/status" and p.get("state") == state, 90, "ota/status " + state)
        b.wait(lambda r, p: r == "ota/status" and p.get("state") == "done" and p.get("version") == "0.2.0", 150,
               "ota/status done 0.2.0")
        b.wait(lambda r, p: r == "hb" and p.get("fw") == "0.2.0", 75, "heartbeat from 0.2.0")

    def bad_checksum():
        b.send("ota", ota_request("t041-badsha", "0.3.0", url + "/ota-good.bin", good, sha="0" * 64, device=a.device))
        p = b.wait(lambda r, p: r == "ota/status" and p.get("state") == "failed", 90, "ota/status failed")
        assert "sha256" in p.get("error", ""), "failed, but not for the checksum: %s" % p
        b.wait(lambda r, p: r == "hb" and p.get("fw") == "0.2.0", 75, "heartbeat: still 0.2.0")

    def roll_back():
        b.send("ota", ota_request("t041-never", "0.2.1", url + "/ota-never-connects.bin", bad, device=a.device))
        b.wait(lambda r, p: r == "ota/status" and p.get("state") == "rebooting", 120, "ota/status rebooting")
        p = b.wait(lambda r, p: r == "ota/status" and p.get("state") == "rolled-back", 240, "ota/status rolled-back")
        assert p.get("version") == "0.2.0", "rolled back to %s, not 0.2.0" % p.get("version")

    try:
        step("online: description + heartbeat", online)
        step("LED follows commands", led)
        step("OTA 0.2.0 lands", ota_good)
        step("bad checksum keeps the old build", bad_checksum)
        step("build that never connects rolls back", roll_back)
    finally:
        server.terminate()
        stop_on_hub(a.ssh)
        b.c.loop_stop()
    for p in b.problems:
        print("PROTOCOL", p)
    fails = sum(r[0] == "FAIL" for r in results) + len(b.problems)
    print("\n%s: %d steps, %d protocol problems" % ("PASS" if not fails else "FAIL", len(results), len(b.problems)))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
