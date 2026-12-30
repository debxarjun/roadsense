#pragma once

// Copy this file to config.h and fill in your private bench-network values.
// config.h is ignored by Git. Never commit Wi-Fi credentials or the API token.
#define WIFI_SSID "YOUR_PRIVATE_2_4_GHZ_WIFI"
#define WIFI_PASSWORD "YOUR_WIFI_PASSWORD"
#define ROADSENSE_API_URL "http://REPLACE_WITH_LAPTOP_IP:8765/api/v1/events"
#define ROADSENSE_API_TOKEN "replace-with-a-random-token-at-least-24-characters"

#define ROAD_SEGMENT "Bench water sensor"
#define ROAD_LATITUDE 0.0
#define ROAD_LONGITUDE 0.0
#define ROAD_EXPOSURE 0.50
#define ROAD_ENVIRONMENT 0.60

// ESP32-S2-DevKitC-1 example pins. Confirm the labels on your actual board.
#define LEVEL_SENSOR_PIN 4
#define SENSOR_ACTIVE_LOW true
#define ALERT_LED_PIN 15

// One non-contact level switch reports a fixed level, not water depth.
#define WATER_EVENT_SEVERITY 0.75
#define LEVEL_DEBOUNCE_SAMPLES 4
#define SAMPLE_INTERVAL_MS 250UL
#define EVENT_RETRY_MS 60000UL

