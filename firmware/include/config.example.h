// Copy this file to config.h in the same folder and fill it in. config.h is git-ignored: never commit it.
#pragma once

#define HW_DEVICE_ID    "desk-light"        // 3-32 characters: a-z, 0-9 and -
#define HW_DEVICE_TITLE "Desk light"

#define HW_WIFI_SSID    "your-wifi-name"
#define HW_WIFI_PASS    "your-wifi-password"

#define HW_MQTT_HOST    "housewise-hub.local"  // the hub; a name ending in .local is looked up with mDNS
#define HW_MQTT_PORT    1883                   // 8883 when HW_MQTT_CA is set
#define HW_MQTT_USER    "desk-light"           // this device's own login on the broker
#define HW_MQTT_PASS    "this-device-password"

// TLS (protocol v0.1 wants it): paste the broker's CA certificate and use port 8883.
// #define HW_MQTT_CA "-----BEGIN CERTIFICATE-----\n...\n-----END CERTIFICATE-----\n"

#define HW_LED_PIN      21   // Waveshare ESP32-S3-Zero: the on-board WS2812 RGB LED
#define HW_LED_LEVEL    40   // 0-255; the LED is bright
#define HW_HEARTBEAT_S  60
#define HW_TEMP_EVERY_S 30

// Test builds (env ota-never-connects in platformio.ini) set HW_TEST_NEVER_CONNECT; never set it here.
