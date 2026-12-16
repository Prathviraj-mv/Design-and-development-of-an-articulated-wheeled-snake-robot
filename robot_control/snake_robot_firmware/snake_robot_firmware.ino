
#include <Arduino.h>
#include <Wire.h>
#include <Adafruit_PWMServoDriver.h>
#include <WiFi.h>
#include <WebServer.h>

// =====================================================
// BTS7960 MOTOR DRIVER
// =====================================================

#define RPWM 25
#define LPWM 26
#define R_EN 27
#define L_EN 14

#define PWM_FREQ 1000
#define PWM_RES 8

// Full 8-bit PWM duty cycle by default; can be changed live from the GUI.
int motorSpeed = 255;

// =====================================================
// PCA9685 SERVO DRIVER
// =====================================================

#define PCA_SDA 21
#define PCA_SCL 22

#define SERVO_FREQ 50

#define SERVOMIN 102
#define SERVOMAX 512

#define SERVO_COUNT 6

Adafruit_PWMServoDriver pwm = Adafruit_PWMServoDriver(0x40);

// PCA9685 channels. The physical robot is wired from segment 3 to segment 1:
// CH0 = Pitch 3, CH1 = Yaw 3, CH2 = Pitch 2, CH3 = Yaw 2,
// CH4 = Pitch 1, CH5 = Yaw 1.
const int servoChannels[SERVO_COUNT] = {
  0, 1, 2, 3, 4, 5
};

// GUI-labeled pitch servos: Pitch 3, Pitch 2, Pitch 1.
const int pitchServoIndices[] = {1, 3, 5};
const int PITCH_SERVO_COUNT = 3;
bool pitchServosReleased = false;

// Initial servo positions
int servoAngles[SERVO_COUNT] = {
  90, 90, 90, 90, 90, 90
};

// =====================================================
// WI-FI COMMAND SERVER
// =====================================================

#define COMMAND_BUFFER_SIZE 100

// Change these two values before uploading. Keep the ESP32 and this computer
// connected to the same Wi-Fi hotspot.
const char *WIFI_SSID = "YOUR_HOTSPOT_NAME";
const char *WIFI_PASSWORD = "YOUR_HOTSPOT_PASSWORD";

WebServer server(80);
char motorDirection = 'X';

// =====================================================
// MOTOR FUNCTIONS
// =====================================================

void stopMotor() {

  analogWrite(RPWM, 0);
  analogWrite(LPWM, 0);
  motorDirection = 'X';
}

void forward() {

  // A Wi-Fi client may repeat commands. Do not pulse the motor off/on when
  // it is already driving forward.
  if (motorDirection == 'W') {
    return;
  }

  stopMotor();

  delay(15);  // short BTS7960 direction-change dead-time

  analogWrite(RPWM, motorSpeed);
  analogWrite(LPWM, 0);
  motorDirection = 'W';

  Serial.println("MOTOR: FORWARD");
}

void reverse() {

  // Same direction commands are intentionally idempotent.
  if (motorDirection == 'S') {
    return;
  }

  stopMotor();

  delay(15);  // short BTS7960 direction-change dead-time

  analogWrite(RPWM, 0);
  analogWrite(LPWM, motorSpeed);
  motorDirection = 'S';

  Serial.println("MOTOR: REVERSE");
}

// =====================================================
// SERVO FUNCTIONS
// =====================================================

int angleToPulse(int angle) {

  angle = constrain(angle, 0, 180);

  return map(angle, 0, 180, SERVOMIN, SERVOMAX);
}

void setServo(int index, int angle) {

  if (index < 0 || index >= SERVO_COUNT) {
    return;
  }

  angle = constrain(angle, 0, 180);

  servoAngles[index] = angle;

  pwm.setPWM(
    servoChannels[index],
    0,
    angleToPulse(angle)
  );
}

bool isPitchServo(int index) {
  for (int i = 0; i < PITCH_SERVO_COUNT; i++) {
    if (pitchServoIndices[i] == index) {
      return true;
    }
  }
  return false;
}

void releasePitchServos() {
  for (int i = 0; i < PITCH_SERVO_COUNT; i++) {
    int index = pitchServoIndices[i];
    pwm.setPWM(servoChannels[index], 0, 0);  // stop the control pulses
  }
  pitchServosReleased = true;
  Serial.println("PITCH SERVOS: PWM RELEASED");
}

void enablePitchServos() {
  pitchServosReleased = false;
  for (int i = 0; i < PITCH_SERVO_COUNT; i++) {
    int index = pitchServoIndices[i];
    setServo(index, servoAngles[index]);
  }
  Serial.println("PITCH SERVOS: PWM ENABLED");
}

void initializeServos() {

  Serial.println("Initializing six servos...");

  for (int i = 0; i < SERVO_COUNT; i++) {

    setServo(i, 90);

    delay(20);
  }

  Serial.println("All servos initialized to 90 degrees.");
}

// =====================================================
// SERVO COMMAND
// FORMAT: A,90,90,90,90,90,90
// =====================================================

void processServoCommand(String cmd) {

  char buffer[COMMAND_BUFFER_SIZE];

  cmd.toCharArray(buffer, sizeof(buffer));

  char *token = strtok(buffer, ",");

  // Skip A
  token = strtok(NULL, ",");

  int values[SERVO_COUNT];

  int count = 0;

  while (token != NULL && count < SERVO_COUNT) {

    char *endPtr;

    long angle = strtol(token, &endPtr, 10);

    if (*token == '\0' ||
        *endPtr != '\0' ||
        angle < 0 ||
        angle > 180) {

      Serial.println("ERROR: Invalid servo angle.");
      return;
    }

    values[count] = (int)angle;

    count++;

    token = strtok(NULL, ",");
  }

  // Validate all six values before updating outputs
  if (count != SERVO_COUNT || token != NULL) {

    Serial.println("ERROR: Exactly six angles required.");
    return;
  }

  // Apply all six angles
  for (int i = 0; i < SERVO_COUNT; i++) {
    // Remember the requested pitch angle, but do not re-enable a released
    // pitch servo just because the GUI sends a complete six-angle packet.
    if (pitchServosReleased && isPitchServo(i)) {
      servoAngles[i] = values[i];
    } else {
      setServo(i, values[i]);
    }
  }

  Serial.print("SERVOS: ");

  for (int i = 0; i < SERVO_COUNT; i++) {

    Serial.print(servoAngles[i]);

    if (i < SERVO_COUNT - 1) {
      Serial.print(",");
    }
  }

  Serial.println();
}

void setMotorSpeed(String value) {
  char *endPtr;
  long speed = strtol(value.c_str(), &endPtr, 10);
  if (value.length() == 0 || *endPtr != '\0' || speed < 0 || speed > 255) {
    Serial.println("ERROR: Motor speed must be 0-255.");
    return;
  }

  motorSpeed = (int)speed;
  if (motorDirection == 'W') {
    analogWrite(RPWM, motorSpeed);
  } else if (motorDirection == 'S') {
    analogWrite(LPWM, motorSpeed);
  }
  Serial.printf("MOTOR SPEED: %d/255\n", motorSpeed);
}

// =====================================================
// MAIN COMMAND PROCESSOR
// =====================================================

void processCommand(String cmd) {

  cmd.trim();

  if (cmd.length() == 0) {
    return;
  }

  Serial.print("RX: ");
  Serial.println(cmd);

  // Motor forward
  if (cmd.equalsIgnoreCase("W")) {

    forward();
  }

  // Motor reverse
  else if (cmd.equalsIgnoreCase("S")) {

    reverse();
  }

  // Motor stop
  else if (
    cmd.equalsIgnoreCase("X") ||
    cmd.equalsIgnoreCase("STOP")
  ) {

    stopMotor();

    Serial.println("MOTOR: STOPPED");
  }

  // Six servo angles
  else if (cmd.startsWith("A,")) {

    processServoCommand(cmd);
  }

  // Motor PWM speed, e.g. V,180
  else if (cmd.startsWith("V,")) {

    setMotorSpeed(cmd.substring(2));
  }

  // Release/re-enable only the GUI-labeled pitch servo PWM signals.
  else if (cmd.equalsIgnoreCase("PITCH_OFF")) {

    releasePitchServos();
  }

  else if (cmd.equalsIgnoreCase("PITCH_ON")) {

    enablePitchServos();
  }

  else {

    Serial.println("ERROR: Unknown command.");
  }
}

void handleStatus() {
  server.send(200, "text/plain", "SNAKE_ROBOT_READY");
}

void handleCommand() {
  if (!server.hasArg("value")) {
    server.send(400, "text/plain", "Missing command value.");
    return;
  }

  processCommand(server.arg("value"));
  server.send(200, "text/plain", "OK");
}

void connectWiFi() {
  WiFi.mode(WIFI_STA);
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
  Serial.print("Connecting to Wi-Fi");

  while (WiFi.status() != WL_CONNECTED) {
    delay(500);
    Serial.print(".");
  }

  Serial.println();
  Serial.print("Wi-Fi connected. ESP32 IP: ");
  Serial.println(WiFi.localIP());
}

// =====================================================
// SETUP
// =====================================================

void setup() {

  Serial.begin(115200);

  delay(1000);

  Serial.println();
  Serial.println("==================================");
  Serial.println("SNAKE ROBOT CONTROLLER");
  Serial.println("ESP32 DEV MODULE");
  Serial.println("==================================");

  // --------------------------------
  // BTS7960 initialization
  // --------------------------------

  pinMode(RPWM, OUTPUT);
  pinMode(LPWM, OUTPUT);

  pinMode(R_EN, OUTPUT);
  pinMode(L_EN, OUTPUT);

  analogWriteResolution(RPWM, PWM_RES);
  analogWriteResolution(LPWM, PWM_RES);

  analogWriteFrequency(RPWM, PWM_FREQ);
  analogWriteFrequency(LPWM, PWM_FREQ);

  stopMotor();

  digitalWrite(R_EN, HIGH);
  digitalWrite(L_EN, HIGH);

  Serial.println("BTS7960 initialized.");

  // --------------------------------
  // PCA9685 initialization
  // --------------------------------

  Wire.begin(PCA_SDA, PCA_SCL);

  pwm.begin();

  pwm.setPWMFreq(SERVO_FREQ);

  delay(200);

  initializeServos();

  connectWiFi();
  server.on("/status", HTTP_GET, handleStatus);
  server.on("/command", HTTP_GET, handleCommand);
  server.begin();
  Serial.println("Wi-Fi command server started on port 80.");

  // --------------------------------
  // Serial ready
  // --------------------------------

  Serial.println();
  Serial.println("CONTROLLER READY");

  Serial.println("Motor commands:");
  Serial.println("W = Forward");
  Serial.println("S = Reverse");
  Serial.println("X / STOP = Stop");

  Serial.println();
  Serial.println("Servo command:");
  Serial.println("A,90,90,90,90,90,90");

  Serial.println();
  Serial.println("Waiting for Python commands...");
}

// =====================================================
// MAIN LOOP
// =====================================================

void loop() {
  server.handleClient();
}
