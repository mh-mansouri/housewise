// Device description (protocol v0.1, ../../../protocol/README.md): a W3C WoT Thing Description 1.1 with the MQTT binding.
// It lives in flash (the Uno has 2 KB of RAM) and goes out as one line. The sketch fills in {{id}}, {{title}},
// {{firmware}} and {{heartbeat_s}}; the bridge fills in {{href}}, because only the bridge knows the broker.
// test/test_bridge.py checks this template against protocol/schemas on a PC, so keep it plain JSON.
#pragma once

static const char DESC_TEMPLATE[] PROGMEM = R"JSON({
  "@context": ["https://www.w3.org/2022/wot/td/v1.1",
    {"mqv": "https://w3c.github.io/wot-binding-templates/ontology/mqtt#", "housewise": "https://housewise.dev/ns#"}],
  "@type": "Thing",
  "id": "urn:housewise:dev:{{id}}",
  "title": "{{title}}",
  "description": "Arduino Uno over USB: DHT11 temperature and humidity, and the board's own LED. Housewise sample.",
  "housewise:protocol": "0.1",
  "housewise:hardware": "arduino-uno",
  "housewise:firmware": "{{firmware}}",
  "housewise:heartbeat_s": {{heartbeat_s}},
  "securityDefinitions": {"basic_sc": {"scheme": "basic", "in": "auto", "description": "MQTT username and password"}},
  "security": "basic_sc",
  "properties": {
    "temperature": {
      "title": "Temperature", "type": "number", "unit": "°C", "minimum": -40, "maximum": 125,
      "readOnly": true, "observable": true,
      "forms": [{"href": "{{href}}", "op": ["readproperty", "observeproperty"],
        "mqv:filter": "housewise/v0/dev/{{id}}/prop/temperature", "mqv:retain": true, "mqv:qos": "1",
        "contentType": "application/json"}]
    },
    "humidity": {
      "title": "Humidity", "type": "number", "unit": "%", "minimum": 0, "maximum": 100,
      "readOnly": true, "observable": true,
      "forms": [{"href": "{{href}}", "op": ["readproperty", "observeproperty"],
        "mqv:filter": "housewise/v0/dev/{{id}}/prop/humidity", "mqv:retain": true, "mqv:qos": "1",
        "contentType": "application/json"}]
    },
    "on": {
      "title": "LED is on", "type": "boolean", "readOnly": true, "observable": true,
      "forms": [{"href": "{{href}}", "op": ["readproperty", "observeproperty"],
        "mqv:filter": "housewise/v0/dev/{{id}}/prop/on", "mqv:retain": true, "mqv:qos": "1",
        "contentType": "application/json"}]
    }
  },
  "actions": {
    "turn_on": {"title": "Turn the LED on", "housewise:risky": false,
      "forms": [{"href": "{{href}}", "op": "invokeaction", "mqv:topic": "housewise/v0/dev/{{id}}/act/turn_on",
        "mqv:qos": "1", "contentType": "application/json"}]},
    "turn_off": {"title": "Turn the LED off", "housewise:risky": false,
      "forms": [{"href": "{{href}}", "op": "invokeaction", "mqv:topic": "housewise/v0/dev/{{id}}/act/turn_off",
        "mqv:qos": "1", "contentType": "application/json"}]}
  },
  "events": {
    "error": {"title": "Error",
      "forms": [{"href": "{{href}}", "op": "subscribeevent", "mqv:filter": "housewise/v0/dev/{{id}}/event/error",
        "mqv:qos": "1", "contentType": "application/json"}]}
  }
})JSON";
