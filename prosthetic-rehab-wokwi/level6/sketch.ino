#include <WiFi.h>
#include <PubSubClient.h>

// Make GROUP identical across nodes and collector, NODE_ID different per node.
const char *GROUP = "change-this-random-id";
const char *NODE_ID = "node-1";
const char *BROKER = "broker.emqx.io";
const int inputs[] = {34, 35, 32};
const char *names[] = {"thumb", "index", "palm"};
const float CONTACT_ON = 20.0, CONTACT_OFF = 12.0, OVERLOAD = 80.0;
WiFiClient connection;
PubSubClient mqtt(connection);
struct Sensor {
  float value = 0, peak = 0;
  bool contact = false;
  unsigned long started = 0, total = 0, last = 0;
  unsigned int contacts = 0;
} sensors[3];
unsigned long lastSample = 0, lastPublish = 0, lastConnect = 0, wifiRetry = 0;
char topic[160];
String bootId;

void sample(unsigned long now) {
  for (int i = 0; i < 3; i++) {
    Sensor &s = sensors[i];
    float raw = analogRead(inputs[i]) * 100.0 / 4095.0;
    s.value = 0.25 * raw + 0.75 * s.value;
    s.peak = max(s.peak, s.value);
    if (!s.contact && s.value >= CONTACT_ON) { s.contact = true; s.started = now; s.contacts++; }
    if (s.contact && s.value <= CONTACT_OFF) {
      s.last = now - s.started; s.total += s.last; s.contact = false;
    }
  }
  bool warning = false;
  for (int i = 0; i < 3; i++) warning |= sensors[i].value >= OVERLOAD;
  digitalWrite(26, warning);
  digitalWrite(25, !warning);
}

void sendSensor(int i, unsigned long now) {
  Sensor &s = sensors[i];
  unsigned long current = s.contact ? now - s.started : 0;
  char payload[420];
  snprintf(payload, sizeof(payload),
    "{\"node\":\"%s\",\"boot\":\"%s\",\"sensor\":\"%s\",\"uptime_ms\":%lu,\"force_pct\":%.1f,\"peak_pct\":%.1f,\"active\":%s,\"current_contact_ms\":%lu,\"last_contact_ms\":%lu,\"total_contact_ms\":%lu,\"contact_count\":%u,\"overload\":%s}",
    NODE_ID, bootId.c_str(), names[i], now, s.value, s.peak, s.contact ? "true" : "false",
    current, s.last, s.total + current, s.contacts, s.value >= OVERLOAD ? "true" : "false");
  Serial.println(payload);
  if (mqtt.connected() && !mqtt.publish(topic, payload)) Serial.println("MQTT publish failed");
}

void setup() {
  Serial.begin(115200);
  analogReadResolution(12);
  pinMode(25, OUTPUT); pinMode(26, OUTPUT);
  snprintf(topic, sizeof(topic), "rehab6/%s/telemetry", GROUP);
  bootId = String((uint32_t)esp_random(), HEX);
  mqtt.setServer(BROKER, 1883); mqtt.setBufferSize(512); mqtt.setSocketTimeout(1);
  WiFi.begin("Wokwi-GUEST", "", 6);
  Serial.println("Level 6 force sensor node started");
}

void loop() {
  unsigned long now = millis();
  if (now - lastSample >= 50) { lastSample = now; sample(now); }
  if (now - lastPublish >= 2000) {
    lastPublish = now;
    for (int i = 0; i < 3; i++) sendSensor(i, now);
  }
  if (WiFi.status() != WL_CONNECTED && now - wifiRetry >= 15000) {
    wifiRetry = now; WiFi.disconnect(); WiFi.begin("Wokwi-GUEST", "", 6);
  }
  if (WiFi.status() == WL_CONNECTED && !mqtt.connected() && now - lastConnect >= 5000) {
    lastConnect = now;
    String clientId = String("rehab6-") + NODE_ID + "-" + bootId;
    if (mqtt.connect(clientId.c_str())) Serial.println("MQTT connected");
    else Serial.printf("MQTT offline: %d\n", mqtt.state());
  }
  if (mqtt.connected()) mqtt.loop();
  delay(10);
}
