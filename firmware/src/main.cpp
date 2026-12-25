// Housewise sample firmware, protocol v0.1 (../../protocol/README.md): an ESP32-S3 with its chip temperature and an
// RGB LED. Uses only what ships with the ESP32 Arduino core (ESP-IDF's MQTT client and cJSON, mbedTLS, Update).
//
// Start-up: Wi-Fi -> MQTT with a last will (avail "offline") -> avail "online", desc, props -> subscribe act/+ and ota.
// OTA (decision 0007): the hub sends an `ota` request; the board downloads it, checks the SHA-256 before it switches,
// reboots, and the new build marks itself valid only after it has reached the broker and sent a heartbeat within
// 120 s. If it crashes, loses power or never gets there, the bootloader starts the old build again, and the old
// build reports `rolled-back`.
#include <Arduino.h>
#include <ESPmDNS.h>
#include <HTTPClient.h>
#include <Preferences.h>
#include <Update.h>
#include <WiFi.h>

#include "cJSON.h"
#include "esp_ota_ops.h"
#include "mbedtls/sha256.h"
#include "mqtt_client.h"

#include "config.h"
#include "description.h"

#ifndef HW_FW_VERSION
#define HW_FW_VERSION "0.0.0"
#endif
#ifndef HW_HARDWARE
#define HW_HARDWARE "esp32-s3"
#endif

static const uint32_t PROVE_WITHIN_MS = 120000;  // decision 0007
#ifdef HW_DOOR_PIN
static const uint32_t DOOR_STEADY_MS = 50;  // a contact chatters when it moves: the new state must hold this long
#endif
static const char *ACTIONS[] = {"turn_on", "turn_off", "toggle"};

static String base;                       // housewise/v0/dev/<id>/
static esp_mqtt_client_handle_t mqtt = nullptr;
static Preferences prefs;                 // NVS: the OTA in progress, so the result can be reported after a reboot
static SemaphoreHandle_t lock = nullptr;   // MQTT task -> loop()

static volatile bool connected = false, justConnected = false;
// Board check (T-074): each heartbeat goes out with QoS 1, so the broker on the service point (where the hub runs)
// answers with a PUBACK. The time from sending to that answer is the round trip to the hub's broker; the next
// heartbeat reports it as rtt_ms. The MQTT task sets these, loop() reads them (32-bit values, so no torn reads).
static volatile int hbMsgId = -1, lastAckId = -1;
static volatile uint32_t hbSentMs = 0, lastAckMs = 0;
static volatile int32_t rttMs = -1;
static String pendingAction, pendingOta;  // filled by the MQTT task, handled in loop()
static bool ledOn = false;
static bool provePending = false;         // this build still has to prove itself (ESP_OTA_IMG_PENDING_VERIFY)
static uint32_t lastHb = 0, lastTemp = 0;

// The Arduino core marks a new build valid at boot unless this returns true; we do it after the first heartbeat.
extern "C" bool verifyRollbackLater() { return true; }

static int pub(const String &sub, const String &json, bool retain, int qos = 1) {
  if (!mqtt) return -1;
  return esp_mqtt_client_publish(mqtt, (base + sub).c_str(), json.c_str(), json.length(), qos, retain ? 1 : 0);
}

static String jsonText(const char *s) {   // a JSON string, escaped
  cJSON *v = cJSON_CreateString(s);
  char *out = cJSON_PrintUnformatted(v);
  String r(out);
  cJSON_free(out);
  cJSON_Delete(v);
  return r;
}

static void sendError(const char *message, const char *code, const char *action = nullptr) {
  cJSON *o = cJSON_CreateObject();
  cJSON_AddStringToObject(o, "message", message);
  if (code) cJSON_AddStringToObject(o, "code", code);
  if (action) cJSON_AddStringToObject(o, "action", action);
  char *out = cJSON_PrintUnformatted(o);
  pub("event/error", out, false);
  cJSON_free(out);
  cJSON_Delete(o);
}

static void otaStatus(const char *id, const char *state, int progress = -1, const char *version = nullptr,
                      const char *error = nullptr) {
  cJSON *o = cJSON_CreateObject();
  cJSON_AddStringToObject(o, "id", id);
  cJSON_AddStringToObject(o, "state", state);
  if (progress >= 0) cJSON_AddNumberToObject(o, "progress", progress);
  if (version) cJSON_AddStringToObject(o, "version", version);
  if (error) cJSON_AddStringToObject(o, "error", error);
  char *out = cJSON_PrintUnformatted(o);
  pub("ota/status", out, false);
  Serial.printf("ota/status %s\n", out);
  cJSON_free(out);
  cJSON_Delete(o);
}

static void setLed(bool on) {
  ledOn = on;
  uint8_t v = on ? HW_LED_LEVEL : 0;
  neopixelWrite(HW_LED_PIN, v, v, v);  // white: the same in any colour order
  pub("prop/on", on ? "true" : "false", true);
}

#ifdef HW_DOOR_PIN
// The contact sits between the pin and GND, with the chip's own pull-up: closed (door shut) reads LOW.
// Open door, loose plug and cut wire all read HIGH, so a broken sensor says "open", never "shut".
static bool doorOpen = false;

static void sendDoor() { pub("prop/open", doorOpen ? "true" : "false", true); }

static void startDoor() {
  pinMode(HW_DOOR_PIN, INPUT_PULLUP);
  delay(5);  // the pull-up needs a moment to lift the wire
  doorOpen = digitalRead(HW_DOOR_PIN) == HIGH;
}

static void checkDoor() {
  static bool last = doorOpen;
  static uint32_t since = 0;
#ifdef HW_TEST_DOOR_S  // test build: nothing wired; the pin's own pull-down and pull-up play the door
  bool shut = (millis() / (HW_TEST_DOOR_S * 1000UL)) % 2 == 0;
  pinMode(HW_DOOR_PIN, shut ? INPUT_PULLDOWN : INPUT_PULLUP);
  delay(1);
#endif
  bool now = digitalRead(HW_DOOR_PIN) == HIGH;
  if (now != last) {
    last = now;
    since = millis();
  } else if (now != doorOpen && millis() - since >= DOOR_STEADY_MS) {
    doorOpen = now;
    Serial.printf("Door: %s\n", doorOpen ? "open" : "shut");
    if (connected) sendDoor();  // not connected: onConnected() sends the state of that moment
  }
}
#endif

static void sendTemperature() {
  float c = temperatureRead();  // the chip's own sensor
  if (isnan(c)) {
    sendError("Temperature sensor did not answer", "sensor_timeout");
    return;
  }
  pub("prop/temperature", String(roundf(c * 10) / 10, 1), true);
}

static bool sendHeartbeat() {
  String hb = String("{\"uptime_s\":") + (millis() / 1000) + ",\"fw\":\"" HW_FW_VERSION "\",\"rssi_dbm\":" +
              constrain(WiFi.RSSI(), -127, 0) + ",\"heap_free\":" + ESP.getFreeHeap();
  if (rttMs >= 0) hb += String(",\"rtt_ms\":") + min((int32_t)60000, (int32_t)rttMs);
  hb += "}";
  uint32_t t = millis();
  int id = pub("hb", hb, false, 1);  // QoS 1: the PUBACK times the round trip (board check, T-074)
  if (id > 0) {
    hbSentMs = t;
    hbMsgId = id;
    if (lastAckId == id) {  // the answer came before we noted the id (a fast local broker)
      rttMs = lastAckMs - t;
      hbMsgId = -1;
    }
  }
  return id >= 0;
}

static String description(const String &href) {
  String d(DESC_TEMPLATE);
#ifdef HW_DOOR_PIN
  d.replace("{{door}}", DESC_DOOR);  // first: the block has {{id}} and {{href}} of its own
#else
  d.replace("{{door}}", "");
#endif
  d.replace("{{id}}", HW_DEVICE_ID);
  d.replace("{{title}}", HW_DEVICE_TITLE);
  d.replace("{{hardware}}", HW_HARDWARE);
  d.replace("{{firmware}}", HW_FW_VERSION);
  d.replace("{{heartbeat_s}}", String(HW_HEARTBEAT_S));
  d.replace("{{href}}", href);
  return d;
}

// ---- OTA -------------------------------------------------------------------------------------------------------

static bool validVersion(const char *v) {
  int a, b, c;
  char end;
  return v && sscanf(v, "%d.%d.%d%c", &a, &b, &c, &end) == 3;
}

static void runOta(const String &body) {
  cJSON *req = cJSON_Parse(body.c_str());
  const char *id = req ? cJSON_GetStringValue(cJSON_GetObjectItem(req, "id")) : nullptr;
  const char *version = req ? cJSON_GetStringValue(cJSON_GetObjectItem(req, "version")) : nullptr;
  const char *url = req ? cJSON_GetStringValue(cJSON_GetObjectItem(req, "url")) : nullptr;
  const char *sha = req ? cJSON_GetStringValue(cJSON_GetObjectItem(req, "sha256")) : nullptr;
  cJSON *sizeItem = req ? cJSON_GetObjectItem(req, "size") : nullptr;
  long size = cJSON_IsNumber(sizeItem) ? (long)sizeItem->valuedouble : 0;
  const esp_partition_t *slot = esp_ota_get_next_update_partition(nullptr);
  String okId = (id && strlen(id) && strlen(id) <= 40) ? String(id) : String("unknown");

  if (!id || !validVersion(version) || !url || !(String(url).startsWith("http://") || String(url).startsWith("https://")) ||
      !sha || strlen(sha) != 64 || size <= 0) {
    otaStatus(okId.c_str(), "failed", -1, nullptr, "bad ota request");
  } else if (!slot || (uint32_t)size > slot->size) {
    otaStatus(id, "failed", -1, nullptr, "firmware is larger than the update slot");
  } else if (strcmp(version, HW_FW_VERSION) == 0) {
    otaStatus(id, "done", -1, version);  // already running it
  } else {
    HTTPClient http;
    http.setTimeout(15000);
    http.begin(url);
    int code = http.GET();
    long length = http.getSize();
    if (code != 200) {
      otaStatus(id, "failed", -1, nullptr, ("download answered " + String(code)).c_str());
    } else if (length != size) {
      otaStatus(id, "failed", -1, nullptr, "download size does not match");
    } else if (!Update.begin(size)) {
      otaStatus(id, "failed", -1, nullptr, Update.errorString());
    } else {
      prefs.putString("ota_id", id);
      prefs.putString("ota_to", version);
      prefs.putString("ota_from", HW_FW_VERSION);
      otaStatus(id, "downloading", 0);
      mbedtls_sha256_context ctx;
      mbedtls_sha256_init(&ctx);
      mbedtls_sha256_starts_ret(&ctx, 0);
      WiFiClient *stream = http.getStreamPtr();
      uint8_t buf[2048];
      long done = 0;
      int lastStep = 0;
      uint32_t idleSince = millis();
      bool ok = true;
      while (done < size) {
        size_t avail = stream->available();
        if (!avail) {
          if (!http.connected() || millis() - idleSince > 15000) { ok = false; break; }
          delay(5);
          continue;
        }
        int n = stream->readBytes(buf, min(avail, sizeof(buf)));
        if (n <= 0) continue;
        idleSince = millis();
        mbedtls_sha256_update_ret(&ctx, buf, n);
        if (Update.write(buf, n) != (size_t)n) { ok = false; break; }
        done += n;
        int step = done * 10 / size;  // a status every 10 %
        if (step != lastStep && step < 10) {
          lastStep = step;
          otaStatus(id, "downloading", step * 10);
        }
      }
      uint8_t digest[32];
      mbedtls_sha256_finish_ret(&ctx, digest);
      mbedtls_sha256_free(&ctx);
      char hex[65];
      for (int i = 0; i < 32; i++) sprintf(hex + 2 * i, "%02x", digest[i]);
      if (!ok) {
        Update.abort();
        otaStatus(id, "failed", -1, nullptr, "download broke off");
        prefs.clear();
      } else {
        otaStatus(id, "verifying");
        if (strcasecmp(hex, sha) != 0) {  // checked before the switch: the old build stays
          Update.abort();
          otaStatus(id, "failed", -1, nullptr, "sha256 does not match");
          prefs.clear();
        } else if (!Update.end(true)) {
          otaStatus(id, "failed", -1, nullptr, Update.errorString());
          prefs.clear();
        } else {
          otaStatus(id, "rebooting");
          delay(1000);  // let the status leave
          esp_restart();
        }
      }
    }
    http.end();
  }
  if (req) cJSON_Delete(req);
}

// After a reboot: report how the last OTA ended. Called once the broker is reached.
static void reportOtaResult() {
  String id = prefs.getString("ota_id", "");
  if (id.isEmpty()) return;
  String to = prefs.getString("ota_to", "");
  if (to == HW_FW_VERSION) {
    if (!provePending) {  // proven (see loop) or rollback is off in this build
      otaStatus(id.c_str(), "done", -1, HW_FW_VERSION);
      prefs.clear();
    }
  } else {  // the old build runs again: the new one did not prove itself
    String err = to + " did not reach the broker within 120 s";
    otaStatus(id.c_str(), "rolled-back", -1, HW_FW_VERSION, err.c_str());
    prefs.clear();
  }
}

// ---- MQTT ------------------------------------------------------------------------------------------------------

static void onMqtt(void *, esp_event_base_t, int32_t eventId, void *data) {
  auto *e = (esp_mqtt_event_handle_t)data;
  switch ((esp_mqtt_event_id_t)eventId) {
    case MQTT_EVENT_CONNECTED:
      connected = true;
      justConnected = true;
      break;
    case MQTT_EVENT_DISCONNECTED:
      connected = false;
      hbMsgId = -1;  // a heartbeat resent after a reconnect would time the outage, not the network
      break;
    case MQTT_EVENT_PUBLISHED:  // the broker's PUBACK for a QoS 1 message
      if (e->msg_id == hbMsgId) {
        rttMs = millis() - hbSentMs;
        hbMsgId = -1;
      } else {
        lastAckMs = millis();
        lastAckId = e->msg_id;
      }
      break;
    case MQTT_EVENT_DATA: {
      if (e->current_data_offset != 0 || e->data_len != e->total_data_len) break;  // only whole messages
      String topic(e->topic, e->topic_len), body(e->data, e->data_len);
      if (!topic.startsWith(base)) break;
      String rest = topic.substring(base.length());
      xSemaphoreTake(lock, portMAX_DELAY);
      if (rest == "ota") pendingOta = body;
      else if (rest.startsWith("act/")) pendingAction = rest.substring(4) + "\n" + body;
      xSemaphoreGive(lock);
      break;
    }
    default:
      break;
  }
}

static String brokerHost() {
  String host(HW_MQTT_HOST);
#ifndef HW_MQTT_CA  // with TLS the certificate names the host, so keep the name
  if (host.endsWith(".local")) {
    MDNS.begin(HW_DEVICE_ID);
    IPAddress ip = MDNS.queryHost(host.substring(0, host.length() - 6), 3000);
    if (ip != IPAddress(0, 0, 0, 0)) return ip.toString();
    Serial.printf("mDNS: %s not found, trying the name\n", host.c_str());
  }
#endif
  return host;
}

static String href() {
#ifdef HW_MQTT_CA
  return String("mqtts://") + HW_MQTT_HOST + ":" + HW_MQTT_PORT;
#else
  return String("mqtt://") + HW_MQTT_HOST + ":" + HW_MQTT_PORT;
#endif
}

static void startMqtt() {
  static String uri, will;  // the client keeps pointers to these
#ifdef HW_MQTT_CA
  uri = "mqtts://" + brokerHost() + ":" + HW_MQTT_PORT;
#else
  uri = "mqtt://" + brokerHost() + ":" + HW_MQTT_PORT;
#endif
  will = base + "avail";
  esp_mqtt_client_config_t cfg = {};
  cfg.uri = uri.c_str();
  cfg.client_id = HW_DEVICE_ID;
  cfg.username = HW_MQTT_USER;
  cfg.password = HW_MQTT_PASS;
  cfg.lwt_topic = will.c_str();
  cfg.lwt_msg = "\"offline\"";
  cfg.lwt_qos = 1;
  cfg.lwt_retain = 1;
  cfg.keepalive = 30;
  cfg.buffer_size = 4096;      // the description is ~3 KB
  cfg.out_buffer_size = 4096;
#ifdef HW_MQTT_CA
  cfg.cert_pem = HW_MQTT_CA;
#endif
  mqtt = esp_mqtt_client_init(&cfg);
  esp_mqtt_client_register_event(mqtt, MQTT_EVENT_ANY, onMqtt, nullptr);
  esp_mqtt_client_start(mqtt);  // it reconnects by itself after a drop
  Serial.printf("MQTT: %s as %s\n", uri.c_str(), HW_MQTT_USER);
}

static void onConnected() {
  pub("avail", "\"online\"", true);
  pub("desc", description(href()), true);
  setLed(ledOn);
  sendTemperature();
#ifdef HW_DOOR_PIN
  sendDoor();
#endif
  esp_mqtt_client_subscribe(mqtt, (base + "act/+").c_str(), 1);
  esp_mqtt_client_subscribe(mqtt, (base + "ota").c_str(), 1);
  if (sendHeartbeat()) {
    lastHb = millis();
    if (provePending) {  // decision 0007: reached the broker and sent a heartbeat in time
      esp_ota_mark_app_valid_cancel_rollback();
      provePending = false;
      Serial.println("OTA: this build proved itself and is now valid");
    }
  }
  reportOtaResult();
}

static void handleAction(const String &name, const String &body) {
  bool known = false;
  for (const char *a : ACTIONS) known |= name == a;
  if (!known) {
    bool nameOk = name.length() && name.length() <= 32 && isLowerCase(name[0]);
    for (char c : name) nameOk &= isLowerCase(c) || isDigit(c) || c == '_';
    sendError("Unknown action", "unknown_action", nameOk ? name.c_str() : nullptr);
    return;
  }
  String b = body;
  b.trim();
  if (b.length() && b != "null") {
    sendError("This action takes no input; send null", "bad_input", name.c_str());
    return;
  }
  if (name == "turn_on") setLed(true);
  else if (name == "turn_off") setLed(false);
  else setLed(!ledOn);
}

// ---- Arduino -----------------------------------------------------------------------------------------------------

void setup() {
  Serial.begin(115200);
  delay(300);
  base = String("housewise/v0/dev/") + HW_DEVICE_ID + "/";
  lock = xSemaphoreCreateMutex();
  prefs.begin("housewise", false);
  neopixelWrite(HW_LED_PIN, 0, 0, 0);
#ifdef HW_DOOR_PIN
  startDoor();
#endif

  esp_ota_img_states_t state;
  const esp_partition_t *running = esp_ota_get_running_partition();
  provePending = esp_ota_get_state_partition(running, &state) == ESP_OK && state == ESP_OTA_IMG_PENDING_VERIFY;
  Serial.printf("\nHousewise %s %s on %s, slot %s%s\n", HW_DEVICE_ID, HW_FW_VERSION, HW_HARDWARE, running->label,
                provePending ? ", must prove itself within 120 s" : "");

  WiFi.mode(WIFI_STA);
  WiFi.setAutoReconnect(true);
  WiFi.begin(HW_WIFI_SSID, HW_WIFI_PASS);
}

void loop() {
  static bool started = false;
  if (provePending && millis() > PROVE_WITHIN_MS) {
    Serial.println("OTA: no heartbeat within 120 s, going back to the old build");
    delay(200);
    esp_ota_mark_app_invalid_rollback_and_reboot();
  }
#ifndef HW_TEST_NEVER_CONNECT
  if (!started && WiFi.status() == WL_CONNECTED) {
    Serial.printf("Wi-Fi: %s, %d dBm\n", WiFi.localIP().toString().c_str(), WiFi.RSSI());
    startMqtt();
    started = true;
  }
#endif
  if (justConnected) {
    justConnected = false;
    onConnected();
  }
  String action, ota;
  xSemaphoreTake(lock, portMAX_DELAY);
  action = pendingAction;
  pendingAction = "";
  ota = pendingOta;
  pendingOta = "";
  xSemaphoreGive(lock);
  if (action.length()) {
    int nl = action.indexOf('\n');
    handleAction(action.substring(0, nl), action.substring(nl + 1));
  }
  if (ota.length()) runOta(ota);
#ifdef HW_DOOR_PIN
  checkDoor();
#endif
  if (connected && millis() - lastHb >= HW_HEARTBEAT_S * 1000UL) {
    sendHeartbeat();
    lastHb = millis();
  }
  if (connected && millis() - lastTemp >= HW_TEMP_EVERY_S * 1000UL) {
    sendTemperature();
    lastTemp = millis();
  }
  delay(20);
}
