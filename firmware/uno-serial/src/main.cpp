// Housewise sample for the Arduino Uno (protocol v0.1 over USB serial, see ../README.md).
//
// The Uno has no network, so it says what an ESP32 would publish as text lines, "<topic after the device's prefix> <JSON>":
//     desc {...}      prop/temperature 21.5      prop/on true      hb {"uptime_s":61,"fw":"0.1.0"}
// and it listens for two kinds of line:
//     hello                  -> it sends its description and every value again
//     act/turn_on null       -> it does it, and answers with the new value
// bridge/serial_bridge.py checks each line and passes it on to the home's MQTT broker.
//
// Wiring: DHT11 module, + to 5V, - to GND, signal to pin 2. The LED is the board's own (pin 13). 5 V only, from USB.
#include <Arduino.h>
#include <DHT.h>

#include "description.h"

const unsigned long READ_MS = 10000UL;   // a DHT11 is slow; every 10 s is plenty for a room
DHT dht(DHT_PIN, DHT_KIND);

bool led = false;
float temperature = NAN, humidity = NAN;
bool sensor_lost = false;
unsigned long last_read = 0, last_hb = 0;
char line[48];                           // commands are short; a longer line is dropped whole
uint8_t used = 0;
bool too_long = false;

// The description from flash, on one line, with the {{...}} the Uno knows filled in. {{href}} stays for the bridge.
void send_description() {
  Serial.print(F("desc "));
  for (const char *p = DESC_TEMPLATE;;) {
    char c = pgm_read_byte(p);
    if (!c) break;
    if (c == '\n') {                     // the line break and the spaces after it
      do { c = pgm_read_byte(++p); } while (c == ' ' || c == '\n');
      continue;
    }
    if (c == '{' && pgm_read_byte(p + 1) == '{') {
      const __FlashStringHelper *fill = nullptr;
      uint8_t len = 0;
      if (!strncmp_P("{{id}}", p, 6)) { fill = F(HW_ID); len = 6; }
      else if (!strncmp_P("{{title}}", p, 9)) { fill = F(HW_TITLE); len = 9; }
      else if (!strncmp_P("{{firmware}}", p, 12)) { fill = F(HW_FW_VERSION); len = 12; }
      else if (!strncmp_P("{{heartbeat_s}}", p, 15)) { Serial.print(HW_HEARTBEAT_S); p += 15; continue; }
      if (fill) { Serial.print(fill); p += len; continue; }
    }
    Serial.write(c);
    p++;
  }
  Serial.println();
}

void send_led() { Serial.println(led ? F("prop/on true") : F("prop/on false")); }

void send_climate() {
  if (isnan(temperature) || isnan(humidity)) return;   // nothing measured yet: say nothing, never a made-up value
  Serial.print(F("prop/temperature "));
  Serial.println(temperature, 1);
  Serial.print(F("prop/humidity "));
  Serial.println(humidity, 0);
}

void send_heartbeat() {
  Serial.print(F("hb {\"uptime_s\":"));
  Serial.print(millis() / 1000UL);
  Serial.println(F(",\"fw\":\"" HW_FW_VERSION "\"}"));
}

void read_sensor() {
  float h = dht.readHumidity(), t = dht.readTemperature();
  if (isnan(h) || isnan(t)) {
    if (!sensor_lost) Serial.println(F("event/error {\"message\":\"The temperature sensor does not answer. Check its 3 wires.\",\"code\":\"sensor_lost\"}"));
    sensor_lost = true;                  // said once, not every 10 s
    return;
  }
  bool changed = sensor_lost || isnan(temperature) || fabs(t - temperature) >= 0.2 || fabs(h - humidity) >= 1;
  sensor_lost = false;
  if (!changed) return;
  temperature = t;
  humidity = h;
  send_climate();
}

void handle(const char *text) {
  if (!strcmp_P(text, PSTR("hello"))) {
    send_description();
    send_led();
    send_climate();
    send_heartbeat();
  } else if (!strcmp_P(text, PSTR("act/turn_on null"))) {
    digitalWrite(LED_BUILTIN, led = true);
    send_led();
  } else if (!strcmp_P(text, PSTR("act/turn_off null"))) {
    digitalWrite(LED_BUILTIN, led = false);
    send_led();
  } else {
    Serial.println(F("event/error {\"message\":\"The board does not know this command\",\"code\":\"unknown_action\"}"));
  }
}

void listen() {
  while (Serial.available()) {
    char c = Serial.read();
    if (c == '\r') continue;
    if (c != '\n') {
      if (used < sizeof(line) - 1) line[used++] = c;
      else too_long = true;
      continue;
    }
    line[used] = 0;
    if (used && !too_long) handle(line);
    used = 0;
    too_long = false;
  }
}

void setup() {
  pinMode(LED_BUILTIN, OUTPUT);
  Serial.begin(115200);
  dht.begin();
  handle("hello");
}

void loop() {
  listen();
  unsigned long now = millis();
  if (now - last_read >= READ_MS) { last_read = now; read_sensor(); }
  if (now - last_hb >= HW_HEARTBEAT_S * 1000UL) { last_hb = now; send_heartbeat(); }
}
