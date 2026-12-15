// Device description (protocol v0.1, ../../protocol/README.md): a W3C WoT Thing Description 1.1 with the MQTT binding.
// The firmware fills in {{id}}, {{title}}, {{hardware}}, {{firmware}}, {{heartbeat_s}} and {{href}} at start-up.
// firmware/test/check_description.py checks this template against protocol/schemas on a PC, so keep it plain JSON.
#pragma once

static const char DESC_TEMPLATE[] = R"JSON({
  "@context": ["https://www.w3.org/2022/wot/td/v1.1",
    {"mqv": "https://w3c.github.io/wot-binding-templates/ontology/mqtt#", "housewise": "https://housewise.dev/ns#"}],
  "@type": "Thing",
  "id": "urn:housewise:dev:{{id}}",
  "title": "{{title}}",
  "description": "ESP32-S3 board: chip temperature and an RGB LED, USB powered. Housewise sample firmware.",
  "housewise:protocol": "0.1",
  "housewise:hardware": "{{hardware}}",
  "housewise:firmware": "{{firmware}}",
  "housewise:heartbeat_s": {{heartbeat_s}},
  "securityDefinitions": {"basic_sc": {"scheme": "basic", "in": "auto", "description": "MQTT username and password"}},
  "security": "basic_sc",
  "properties": {
    "temperature": {
      "title": "Chip temperature", "type": "number", "unit": "°C", "minimum": -40, "maximum": 125,
      "description": "The ESP32-S3's own sensor: reads warmer than the room.",
      "readOnly": true, "observable": true,
      "forms": [{"href": "{{href}}", "op": ["readproperty", "observeproperty"],
        "mqv:filter": "housewise/v0/dev/{{id}}/prop/temperature", "mqv:retain": true, "mqv:qos": "1",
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
        "mqv:qos": "1", "contentType": "application/json"}]},
    "toggle": {"title": "Toggle the LED", "housewise:risky": false,
      "forms": [{"href": "{{href}}", "op": "invokeaction", "mqv:topic": "housewise/v0/dev/{{id}}/act/toggle",
        "mqv:qos": "1", "contentType": "application/json"}]}
  },
  "events": {
    "error": {"title": "Error",
      "forms": [{"href": "{{href}}", "op": "subscribeevent", "mqv:filter": "housewise/v0/dev/{{id}}/event/error",
        "mqv:qos": "1", "contentType": "application/json"}]}
  }
})JSON";
