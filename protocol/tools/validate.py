#!/usr/bin/env python3
"""Check the Housewise protocol v0.1 examples and must-fail cases against the schemas.

    pip install -r protocol/tools/requirements.txt
    python protocol/tools/validate.py         schemas, examples, must-fail cases
    python protocol/tools/validate.py --wot   also check each description against the official
                                              W3C WoT Thing Description 1.1 JSON Schema (downloads it)

Exit code 0 when everything passes, 1 otherwise.
"""
import copy
import json
import re
import sys
import urllib.request
from pathlib import Path

from jsonschema import Draft7Validator, Draft202012Validator

ROOT = Path(__file__).resolve().parent.parent  # protocol/
TD_SCHEMA_URL = "https://www.w3.org/2022/wot/td-schema/v1.1"  # W3C's published TD 1.1 JSON Schema
TOPIC = re.compile(r"^housewise/v0/dev/(?P<dev>[a-z0-9][a-z0-9-]{1,30}[a-z0-9])/(?P<rest>.+)$")
FIXED = {"avail": "avail", "hb": "heartbeat", "ota": "ota-request", "ota/status": "ota-status",
         "event/error": "error"}


def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


SCHEMA = {p.name[: -len(".schema.json")]: load(p) for p in (ROOT / "schemas").glob("*.schema.json")}


def errors(schema, value, cls=Draft202012Validator):
    return ["%s: %s" % ("/".join(map(str, e.absolute_path)) or "(top)", e.message)
            for e in cls(schema).iter_errors(value)]


def device_id(desc):
    return desc["id"].rsplit(":", 1)[-1]


def check_description(desc):
    found = errors(SCHEMA["description"], desc)
    if found:
        return found
    base = "housewise/v0/dev/%s" % device_id(desc)
    for group, kind, key in (("properties", "prop", "mqv:filter"), ("actions", "act", "mqv:topic"),
                             ("events", "event", "mqv:filter")):
        for name, item in desc.get(group, {}).items():
            want = "%s/%s/%s" % (base, kind, name)
            found += ["%s/%s: topic must be %s" % (group, name, want)
                      for form in item["forms"] if form[key] != want]
    return found


def check_message(desc, topic, payload):
    """A message is checked against the fixed schemas or against the device's own description."""
    m = TOPIC.match(topic)
    if not m:
        return ["%s: not an housewise/v0/dev/<id>/... topic" % topic]
    if m["dev"] != device_id(desc):
        return ["%s: not a topic of device %s" % (topic, device_id(desc))]
    rest = m["rest"]
    if rest == "desc":
        return check_description(payload)
    if rest in FIXED:
        return errors(SCHEMA[FIXED[rest]], payload)
    kind, _, name = rest.partition("/")
    group = {"prop": "properties", "act": "actions", "event": "events"}.get(kind)
    item = desc.get(group, {}).get(name) if group and name else None
    if item is None:
        return ["%s: no such %s in the description" % (topic, group or "topic")]
    if kind == "prop":
        return errors(item, payload)  # a WoT data schema is read as JSON Schema; TD-only keys are ignored
    data = item.get("input" if kind == "act" else "data")
    if data is None:
        return [] if payload is None else ["%s: takes no payload; send null" % topic]
    return errors(data, payload)


def edit(desc, case):
    desc = copy.deepcopy(desc)
    path, value = (case["set"][0], case["set"][1]) if "set" in case else (case["drop"], None)
    target = desc
    for key in path[:-1]:
        target = target[key]
    if "set" in case:
        target[path[-1]] = value
    else:
        del target[path[-1]]
    return desc


def main():
    wot = None
    if "--wot" in sys.argv[1:]:
        with urllib.request.urlopen(TD_SCHEMA_URL, timeout=30) as r:
            wot = json.loads(r.read().decode("utf-8"))
    bad, devices = 0, {}
    for path in sorted((ROOT / "examples").glob("*.json")):
        example = load(path)
        desc = example["description"]
        found = check_description(desc)
        for msg in example["messages"]:
            found += check_message(desc, msg["topic"], msg["payload"])
        if wot is not None:
            found += ["WoT TD 1.1: " + e for e in errors(wot, desc, Draft7Validator)]
        devices[device_id(desc)] = desc
        extra = " + WoT TD 1.1" if wot is not None else ""
        print("OK   %s (%d messages%s)" % (path.name, len(example["messages"]), extra) if not found
              else "FAIL %s" % path.name)
        for e in found:
            print("       " + e)
        bad += bool(found)
    for case in load(ROOT / "tests" / "must-fail.json"):
        desc = edit(devices[case["device"]], case) if ("set" in case or "drop" in case) else devices[case["device"]]
        found = check_description(desc)
        if "topic" in case:
            found += check_message(desc, case["topic"], case["payload"])
        print(("OK   caught: %s" if found else "FAIL not caught: %s") % case["why"])
        bad += not found
    print("All checks passed." if not bad else "%d check(s) failed." % bad)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
