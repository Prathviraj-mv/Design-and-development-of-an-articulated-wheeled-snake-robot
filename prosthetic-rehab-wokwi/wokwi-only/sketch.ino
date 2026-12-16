#include <Wire.h>
#include <Adafruit_GFX.h>
#include <Adafruit_SSD1306.h>

// Force values and thresholds are illustrative only; see README.
const int sensorPins[] = {34, 35, 32};
const char *sensorNames[] = {"THUMB", "INDEX", "PALM"};
const int GREEN_LED = 25, RED_LED = 26, PAGE_BUTTON = 33;
const float CONTACT_ON = 20, CONTACT_OFF = 12, OVERLOAD = 80;
Adafruit_SSD1306 display(128, 64, &Wire, -1);
struct Sensor {
  float force = 0, peak = 0;
  bool active = false;
  unsigned long start = 0, total = 0, last = 0;
  unsigned int contacts = 0;
};
Sensor sensors[3];
unsigned long sampleAt = 0, displayAt = 0, reportAt = 0, buttonAt = 0;
int page = 0;
bool buttonPrevious = false, displayReady = false;

void sampleSensors(unsigned long now) {
  bool warning = false;
  for (int i = 0; i < 3; i++) {
    Sensor &s = sensors[i];
    float input = analogRead(sensorPins[i]) * 100.0f / 4095.0f;
    s.force = 0.25f * input + 0.75f * s.force;
    s.peak = max(s.peak, s.force);
    if (!s.active && s.force >= CONTACT_ON) {
      s.active = true; s.start = now; s.contacts++;
    } else if (s.active && s.force <= CONTACT_OFF) {
      s.last = now - s.start; s.total += s.last; s.active = false;
    }
    warning |= s.force >= OVERLOAD;
  }
  digitalWrite(RED_LED, warning);
  digitalWrite(GREEN_LED, !warning);
}

unsigned long currentDuration(const Sensor &s, unsigned long now) {
  return s.active ? now - s.start : 0;
}

void drawDisplay(unsigned long now) {
  if (!displayReady) return;
  Sensor &s = sensors[page];
  unsigned long current = currentDuration(s, now);
  display.clearDisplay();
  display.setTextColor(SSD1306_WHITE); display.setTextSize(1);
  display.setCursor(0, 0); display.printf("REHAB - %s", sensorNames[page]);
  display.setCursor(0, 12); display.printf("Force: %.0f%%  %s", s.force, s.force >= OVERLOAD ? "HIGH" : "OK");
  display.setCursor(0, 24); display.printf("Current: %.1f s", current / 1000.0);
  display.setCursor(0, 34); display.printf("Last:    %.1f s", s.last / 1000.0);
  display.setCursor(0, 44); display.printf("Total:   %.1f s", (s.total + current) / 1000.0);
  display.setCursor(0, 54); display.printf("Count: %u  NEXT >", s.contacts);
  display.display();
}

void report(unsigned long now) {
  Serial.println("--- FORCE SENSOR REPORT (simulated values) ---");
  Serial.println("uptime_ms,sensor,force_pct,peak_pct,contact,current_ms,last_ms,total_ms,contacts,overload");
  for (int i = 0; i < 3; i++) {
    Sensor &s = sensors[i];
    unsigned long current = currentDuration(s, now);
    Serial.printf("%lu,%s,%.1f,%.1f,%s,%lu,%lu,%lu,%u,%s\n", now, sensorNames[i],
      s.force, s.peak, s.active ? "yes" : "no", current, s.last, s.total + current,
      s.contacts, s.force >= OVERLOAD ? "yes" : "no");
  }
}

void setup() {
  Serial.begin(115200);
  analogReadResolution(12);
  pinMode(GREEN_LED, OUTPUT); pinMode(RED_LED, OUTPUT); pinMode(PAGE_BUTTON, INPUT_PULLUP);
  Wire.begin(21, 22);
  displayReady = display.begin(SSD1306_SWITCHCAPVCC, 0x3c);
  if (!displayReady) Serial.println("OLED unavailable; serial reporting still works.");
  Serial.println("Prosthetic force rehabilitation simulation. Button cycles sensors.");
}

void loop() {
  unsigned long now = millis();
  bool down = digitalRead(PAGE_BUTTON) == LOW;
  if (down && !buttonPrevious && now - buttonAt > 150) {
    page = (page + 1) % 3; buttonAt = now;
  }
  buttonPrevious = down;
  if (now - sampleAt >= 50) { sampleAt = now; sampleSensors(now); }
  if (now - displayAt >= 200) { displayAt = now; drawDisplay(now); }
  if (now - reportAt >= 2000) { reportAt = now; report(now); }
  delay(5);
}
