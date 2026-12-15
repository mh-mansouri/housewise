"""Check the firmware's device description and its messages against protocol/schemas, on a PC (no board needed).

    pip install -r protocol/tools/requirements.txt
    python firmware/test/check_description.py

Fills the template in src/description.h the way the firmware does, then checks the description and one sample of
every message the firmware sends (prop, hb, event/error, ota/status). Exit code 0 = all pass.
"""
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "protocol" / "tools"))
import validate  # noqa: E402  (protocol/tools/validate.py)

text = (HERE.parent / "src" / "description.h").read_text(encoding="utf-8")
template = re.search(r'R"JSON\((.*)\)JSON"', text, re.S).group(1)
FILL = {"id": "desk-light", "title": "Desk light", "hardware": "esp32-s3-zero", "firmware": "0.1.0",
        "heartbeat_s": "60"}

failed = 0
for href in ("mqtt://housewise-hub.local:1883", "mqtts://housewise-hub.local:8883"):
    t = template
    for k, v in dict(FILL, href=href).items():
        t = t.replace("{{%s}}" % k, v)
    left = re.findall(r"\{\{\w+\}\}", t)
    desc = validate.json.loads(t)
    base = "housewise/v0/dev/desk-light/"
    cases = [("desc", desc), ("avail", "online"), ("avail", "offline"),
             ("prop/temperature", 41.5), ("prop/on", True), ("act/turn_on", None), ("act/toggle", None),
             ("hb", {"uptime_s": 61, "fw": "0.1.0", "rssi_dbm": -58, "heap_free": 201000}),
             ("event/error", {"message": "Unknown action", "action": "blink", "code": "unknown_action"}),
             ("ota/status", {"id": "ota-0001", "state": "downloading", "progress": 40}),
             ("ota/status", {"id": "ota-0001", "state": "verifying"}),
             ("ota/status", {"id": "ota-0001", "state": "rebooting"}),
             ("ota/status", {"id": "ota-0001", "state": "done", "version": "0.2.0"}),
             ("ota/status", {"id": "ota-0001", "state": "failed", "error": "sha256 does not match"}),
             ("ota/status", {"id": "ota-0001", "state": "rolled-back", "version": "0.1.0",
                             "error": "0.2.0 did not reach the broker within 120 s"})]
    found = ["template: unfilled %s" % ", ".join(left)] if left else []
    for topic, payload in cases:
        found += validate.check_message(desc, base + topic, payload)
    for f in found:
        print("FAIL", href, f)
    failed += len(found)
    print("%s %s: description + %d messages" % ("FAIL" if found else "ok  ", href, len(cases) - 1))
sys.exit(1 if failed else 0)
