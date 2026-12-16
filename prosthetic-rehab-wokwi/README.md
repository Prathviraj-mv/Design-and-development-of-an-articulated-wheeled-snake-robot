# Prosthetic grip rehabilitation: Wokwi IoT prototype

An ESP32 monitors three simulated force channels (thumb, index finger and palm), gives local feedback, counts grip/release repetitions, and publishes session statistics over MQTT. This is a sophisticated **single-device cloud-connected prototype**, not a complete level 5 or 6 deployment; IoT level definitions vary by syllabus. It can demonstrate the sensing, edge processing, connectivity and remote monitoring commonly associated with level 4. A genuine multi-node or multi-patient level 5/6 system would need additional devices, a backend, storage, access control and aggregation.

## Run in Wokwi

1. Open https://wokwi.com/projects/new/esp32 and create an ESP32 project.
2. Replace the contents of `sketch.ino` and `diagram.json` with the matching files in this folder. Add a `libraries.txt` file using the project file menu and paste its contents. Wokwi installs the listed libraries.
3. In `sketch.ino`, change `change-this-id` in `TOPIC` to a unique random identifier containing only letters, digits and hyphens. Save the project and press the green play button. Open the serial monitor at 115200 baud.
4. Click each potentiometer and drag its slider: they represent thumb, index and palm force on a 0–100% demonstration scale. Increase all three above 20%, hold for at least 0.3 seconds, then lower them below 12% to count one repetition. The filter adds a short delay.
5. Raise any one knob above 80% to trigger the red warning LED and buzzer; create a gap of 45 percentage points between the highest and lowest channels for an imbalance warning. The green LED indicates no warning. Hold the blue reset button for two seconds to reset session statistics.

## Remote monitoring

Every two seconds the device prints JSON to the serial monitor and, when connected, publishes it to the configured MQTT topic on `broker.emqx.io:1883`. Subscribe to that exact topic using an MQTT client such as MQTT Explorer. Telemetry includes the three channel values, status, repetitions, session peak, mean completed-repetition hold time and percentage of sampled time in overload. `uptime_ms` is elapsed time since boot, not a wall-clock timestamp. A subscriber receives live messages only; the project does not provide a database, historical dashboard or guaranteed delivery. If the broker/network is unavailable, local monitoring continues and missed messages are not queued. MQTT connections can briefly delay loop processing while reconnecting.

The public broker and Wokwi public gateway are for synthetic demonstrations only: traffic is unencrypted and potentially visible to others. Never transmit real patient data, names or identifiers. A real deployment needs authenticated encryption, a private broker, consent, secure storage, audit controls and clinical validation.

## Signals and interpretation

The three potentiometers are **proxies**, not simulated physical force-sensitive resistors. The percentage values are not newtons and are not clinically calibrated. Each reading uses an exponential moving average. Grip starts when the three-channel mean reaches 20%; release occurs at 12% or below, and a grip must last at least 300 ms to count. These thresholds and alert levels are arbitrary demonstration values, not treatment targets. Peak is the highest channel value in the session; overload percentage is based on 50 ms samples. The reset button clears statistics but does not reboot the device.

For real hardware, use appropriately wired FSR voltage dividers, protect the ESP32's 3.3 V ADC inputs, characterize and calibrate each sensor against known loads, and validate placement, drift, hysteresis and repeatability with qualified professionals. The buzzer/LED warnings must not be used as medical safety controls.

## Pin map

| Component | ESP32 connection |
|---|---|
| Thumb, index, palm potentiometer SIG | GPIO 34, 35, 32 |
| Potentiometer power | 3V3 and GND |
| OLED SDA / SCL | GPIO 21 / 22 |
| Green / red LED | GPIO 25 / 26 via 220 Ω resistors |
| Buzzer | GPIO 27 and GND |
| Reset button | GPIO 33 and GND, internal pull-up |

The design uses ADC1 inputs because ADC2 conflicts with ESP32 WiFi. The demonstration has not been clinically evaluated.
