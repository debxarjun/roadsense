#include <WiFi.h>
#include <HTTPClient.h>
#include "config.h"

static unsigned int wetSamples = 0;
static bool wasWet = false;
static unsigned long lastAttemptMs = 0;
static unsigned long lastWifiAttemptMs = 0;

String jsonEscape(const String& value) {
  String escaped;
  escaped.reserve(value.length() + 8);
  for (size_t i = 0; i < value.length(); ++i) {
    const char ch = value[i];
    if (ch == '"' || ch == '\\') escaped += '\\';
    if (ch == '\n') escaped += "\\n";
    else if (ch == '\r') escaped += "\\r";
    else escaped += ch;
  }
  return escaped;
}

bool liquidDetected() {
  const int reading = digitalRead(LEVEL_SENSOR_PIN);
  return SENSOR_ACTIVE_LOW ? reading == LOW : reading == HIGH;
}

bool configReady() {
  const bool invalid =
      String(WIFI_SSID).startsWith("YOUR_") ||
      String(WIFI_PASSWORD).startsWith("YOUR_") ||
      String(ROADSENSE_API_TOKEN).startsWith("replace-with") ||
      String(ROADSENSE_API_URL).indexOf("REPLACE_WITH_LAPTOP_IP") >= 0 ||
      (ROAD_LATITUDE == 0.0 && ROAD_LONGITUDE == 0.0);
  if (invalid) {
    Serial.println("Edit config.h: Wi-Fi, token, laptop URL, and bench coordinates are required.");
    return false;
  }
  return true;
}

bool connectWifi() {
  if (WiFi.status() == WL_CONNECTED) return true;
  Serial.print("Connecting to the configured private Wi-Fi");
  WiFi.mode(WIFI_STA);
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
  const unsigned long started = millis();
  while (WiFi.status() != WL_CONNECTED && millis() - started < 15000UL) {
    delay(300);
    Serial.print(".");
  }
  Serial.println();
  if (WiFi.status() != WL_CONNECTED) {
    Serial.println("Wi-Fi unavailable; the LED still shows the local sensor state.");
    return false;
  }
  Serial.print("Connected. ESP32 IP: ");
  Serial.println(WiFi.localIP());
  return true;
}

bool postWaterEvent() {
  if (!configReady()) return false;
  if (WiFi.status() != WL_CONNECTED) return false;

  WiFiClient client;
  HTTPClient http;
  http.setConnectTimeout(3000);
  http.setTimeout(3000);
  if (!http.begin(client, ROADSENSE_API_URL)) {
    Serial.println("Could not start HTTP request.");
    return false;
  }

  String mac = WiFi.macAddress();
  mac.replace(":", "");
  const String eventId = "esp32-" + mac + "-" + String(millis());
  String body = "{";
  body += "\"event_id\":\"" + eventId + "\",";
  body += "\"segment\":\"" + jsonEscape(String(ROAD_SEGMENT)) + "\",";
  body += "\"latitude\":" + String(ROAD_LATITUDE, 6) + ",";
  body += "\"longitude\":" + String(ROAD_LONGITUDE, 6) + ",";
  body += "\"hazard\":\"waterlogging\",";
  body += "\"severity\":" + String(WATER_EVENT_SEVERITY, 2) + ",";
  body += "\"exposure\":" + String(ROAD_EXPOSURE, 2) + ",";
  body += "\"environment\":" + String(ROAD_ENVIRONMENT, 2) + ",";
  body += "\"source\":\"esp32_level_sensor_demo\",";
  body += "\"evidence\":{\"sensor\":\"non_contact_level_switch\",\"state\":\"wet\",\"unit\":\"binary_level_event\"}";
  body += "}";

  http.addHeader("Content-Type", "application/json");
  http.addHeader("Authorization", String("Bearer ") + ROADSENSE_API_TOKEN);
  const int status = http.POST(body);
  const String response = status > 0 ? http.getString() : http.errorToString(status);
  http.end();

  Serial.printf("RoadSense POST status: %d\n", status);
  Serial.println(response);
  return status >= 200 && status < 300;
}

void setup() {
  Serial.begin(115200);
  pinMode(LEVEL_SENSOR_PIN, INPUT);
  pinMode(ALERT_LED_PIN, OUTPUT);
  digitalWrite(ALERT_LED_PIN, LOW);
  Serial.println();
  Serial.println("RoadSense ESP32 water-level bench demo");
  Serial.println("No motor, steering, brake, or traffic-signal outputs are configured.");

  configReady();
  connectWifi();
}

void loop() {
  if (WiFi.status() != WL_CONNECTED && millis() - lastWifiAttemptMs >= 10000UL) {
    lastWifiAttemptMs = millis();
    connectWifi();
  }

  const bool rawWet = liquidDetected();
  if (rawWet) {
    if (wetSamples < LEVEL_DEBOUNCE_SAMPLES) ++wetSamples;
  } else {
    wetSamples = 0;
  }

  const bool wet = wetSamples >= LEVEL_DEBOUNCE_SAMPLES;
  digitalWrite(ALERT_LED_PIN, wet ? HIGH : LOW);
  if (wet && (!wasWet || millis() - lastAttemptMs >= EVENT_RETRY_MS)) {
    lastAttemptMs = millis();
    if (postWaterEvent()) {
      Serial.println("Water-level event recorded. The LED is the only local response.");
    }
  }
  wasWet = wet;
  delay(SAMPLE_INTERVAL_MS);
}

