#include <WiFi.h>
#include <PubSubClient.h>
#include <Wire.h>
#include <Adafruit_GFX.h>
#include <Adafruit_SSD1306.h>

// Demonstration only: the knobs represent force-sensor signals, not calibrated N.
const char* WIFI_NAME = "Wokwi-GUEST";
const char* MQTT_HOST = "broker.emqx.io";
const int MQTT_PORT = 1883;
// Change this to a unique, non-identifying project ID before starting.
const char* TOPIC = "rehab/demo/change-this-id/telemetry";
const int PINS[] = {34, 35, 32}; // thumb, index, palm; ADC1 works with WiFi
const int LED_OK = 25, LED_WARN = 26, BUZZER = 27, BUTTON = 33;
const float ACTIVE = 20, RELEASE = 12, OVERLOAD = 80, IMBALANCE = 45;
WiFiClient net;
PubSubClient mqtt(net);
Adafruit_SSD1306 oled(128, 64, &Wire, -1);
float f[3] = {0, 0, 0}, peak = 0, sessionPeak = 0;
unsigned long sampleAt = 0, screenAt = 0, publishAt = 0, wifiAt = 0, mqttAt = 0;
unsigned long repStart = 0, totalHold = 0, overloadSamples = 0, samples = 0;
unsigned long pressAt = 0;
unsigned int reps = 0;
bool gripping = false, buttonWasDown = false, ready = false, resetDone = false;
String status = "REST";

void resetSession() {
  reps = 0; peak = 0; sessionPeak = 0; totalHold = 0;
  overloadSamples = 0; samples = 0; gripping = false;
  Serial.println("SESSION RESET");
}

void networkLoop(unsigned long now) {
  if (WiFi.status() != WL_CONNECTED && now - wifiAt >= 10000) {
    wifiAt = now;
    WiFi.disconnect();
    WiFi.begin(WIFI_NAME, "", 6);
    Serial.println("Connecting to Wokwi WiFi...");
  }
  if (WiFi.status() == WL_CONNECTED && !mqtt.connected() && now - mqttAt >= 5000) {
    mqttAt = now;
    String id = "rehab-" + String((uint32_t)ESP.getEfuseMac(), HEX) + "-" + String(random(65536), HEX);
    if (mqtt.connect(id.c_str())) Serial.println("MQTT connected");
    else Serial.printf("MQTT unavailable (%d); local monitoring continues\n", mqtt.state());
  }
  if (mqtt.connected()) mqtt.loop();
}

void sampleSensors(unsigned long now) {
  // Exponential filter reduces jitter; percentages are simulated units.
  for (int i = 0; i < 3; i++) {
    float value = analogRead(PINS[i]) * 100.0f / 4095.0f;
    f[i] = ready ? 0.25f * value + 0.75f * f[i] : value;
  }
  ready = true;
  float avg = (f[0] + f[1] + f[2]) / 3.0f;
  float high = max(f[0], max(f[1], f[2]));
  float low = min(f[0], min(f[1], f[2]));
  bool overload = high >= OVERLOAD;
  bool imbalance = high >= ACTIVE && high - low >= IMBALANCE;
  status = overload ? "OVERLOAD" : imbalance ? "IMBALANCE" : avg >= ACTIVE ? "GRIP" : "REST";
  samples++; if (overload) overloadSamples++;
  sessionPeak = max(sessionPeak, high);
  if (!gripping && avg >= ACTIVE) { gripping = true; repStart = now; peak = high; }
  if (gripping) {
    peak = max(peak, high);
    if (avg <= RELEASE) {
      unsigned long duration = now - repStart;
      if (duration >= 300) {
        reps++; totalHold += duration;
        Serial.printf("REP %u: hold=%lu ms, peak=%.1f%%\n", reps, duration, peak);
      }
      gripping = false;
    }
  }
  digitalWrite(LED_WARN, overload || imbalance);
  digitalWrite(LED_OK, !overload && !imbalance);
  if (overload) tone(BUZZER, 1800); else noTone(BUZZER);
}

void drawScreen() {
  oled.clearDisplay(); oled.setTextColor(SSD1306_WHITE); oled.setTextSize(1);
  oled.setCursor(0, 0); oled.print("REHAB "); oled.print(status);
  oled.setCursor(0, 12); oled.printf("T:%3.0f I:%3.0f P:%3.0f%%", f[0], f[1], f[2]);
  oled.setCursor(0, 24); oled.printf("Reps:%u Peak:%.0f%%", reps, sessionPeak);
  oled.setCursor(0, 36); oled.printf("Hold avg: %.1fs", reps ? totalHold / 1000.0f / reps : 0.0f);
  oled.setCursor(0, 48); oled.print(mqtt.connected() ? "CLOUD: connected" : "CLOUD: offline");
  oled.display();
}

void publishData(unsigned long now) {
  char payload[512];
  snprintf(payload, sizeof(payload),
    "{\"device\":\"prosthetic-demo\",\"uptime_ms\":%lu,\"thumb_pct\":%.1f,\"index_pct\":%.1f,\"palm_pct\":%.1f,\"status\":\"%s\",\"reps\":%u,\"session_peak_pct\":%.1f,\"mean_hold_s\":%.2f,\"overload_sample_pct\":%.1f}",
    now, f[0], f[1], f[2], status.c_str(), reps, sessionPeak,
    reps ? totalHold / 1000.0f / reps : 0.0f, samples ? 100.0f * overloadSamples / samples : 0.0f);
  Serial.println(payload);
  if (mqtt.connected() && !mqtt.publish(TOPIC, payload)) Serial.println("Publish failed");
}

void setup() {
  Serial.begin(115200);
  pinMode(LED_OK, OUTPUT); pinMode(LED_WARN, OUTPUT); pinMode(BUZZER, OUTPUT);
  pinMode(BUTTON, INPUT_PULLUP);
  analogReadResolution(12);
  Wire.begin(21, 22);
  if (!oled.begin(SSD1306_SWITCHCAPVCC, 0x3C)) Serial.println("OLED unavailable");
  mqtt.setServer(MQTT_HOST, MQTT_PORT);
  mqtt.setBufferSize(768);
  WiFi.begin(WIFI_NAME, "", 6);
  Serial.println("Prosthetic rehab demo started. Hold button 2 seconds to reset session.");
}

void loop() {
  unsigned long now = millis();
  bool down = digitalRead(BUTTON) == LOW;
  if (down && !buttonWasDown) { pressAt = now; resetDone = false; }
  if (down && !resetDone && now - pressAt >= 2000) { resetSession(); resetDone = true; }
  buttonWasDown = down;
  if (now - sampleAt >= 50) { sampleAt = now; sampleSensors(now); }
  if (now - screenAt >= 250) { screenAt = now; drawScreen(); }
  if (now - publishAt >= 2000) { publishAt = now; publishData(now); }
  networkLoop(now);
}
