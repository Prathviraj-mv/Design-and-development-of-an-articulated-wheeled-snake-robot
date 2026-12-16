# Wokwi-only prosthetic rehabilitation simulator

This project runs entirely inside Wokwi. One ESP32 reads three custom simulated force sensors representing the thumb, index finger and palm. It measures the current, last and total contact time for each, counts contacts, records peak force, gives a local overload warning, shows measurements on an OLED and prints CSV-style reports in the Wokwi serial monitor.

## Set up in Wokwi

1. Open [a new ESP32 project](https://wokwi.com/projects/new/esp32).
2. Replace the contents of `sketch.ino` with the file from this folder. Replace `diagram.json` with this folder's `diagram.json`.
3. Add a file named `libraries.txt` using the file menu and paste this folder's `libraries.txt` into it.
4. Click the blue **+** in the simulator and select **Custom Chip**. Name it `force`, select C and create it. Replace the generated `force.chip.c` and `force.chip.json` with the files in this folder. Paste the supplied `diagram.json` again if Wokwi added an extra chip when it created the custom chip. The finished diagram should have exactly three custom force chips.
5. Save and press the green **Play** button. No gateway, Python, external dashboard, network or cloud account is needed.

## Demonstrate the system

- Click a custom force chip while the simulation is running and move its slider. The chips from top to bottom are **thumb**, **index**, and **palm**.
- Press the blue **NEXT SENSOR** button to cycle the OLED between sensors. It shows force, current contact time, last contact time, total contact time and contact count.
- Raise a sensor above 20%, hold for a few seconds, then lower it below 12%. Its last contact time and total contact time update. Each sensor is timed separately.
- Raise any sensor above 80% to turn on the red warning LED. The green LED is on when no sensor is above the overload threshold.
- Open the Wokwi serial monitor for a report for all three sensors every two seconds. Readings include simulated uptime in milliseconds, simulated force percentage, peak, current and last contact times, total contact time, contact count and overload status. Data lasts for the current simulation; copy the serial output if you want to retain it. Stopping or restarting the simulation resets the counters.

## What this represents

This is an entirely Wokwi-only **local monitoring prototype**, not the complete cloud architecture in the diagram. Wokwi currently supports only one microcontroller in a simulation; this project has one controller and three sensors. It has no independent controller nodes, remote observer, cloud REST service, database or persistent analytics. Those components require additional simulations and/or services. See [Wokwi's multiple-microcontroller FAQ](https://docs.wokwi.com/faq#how-do-i-use-multiple-microcontrollers-in-a-single-project).

The custom force chips are interactive, idealized sensor-output models. Their percentages are not real force in newtons, and the thresholds are arbitrary demonstration values. The model does not simulate FSR resistance or a physical divider. The analog output uses Wokwi's virtual ADC convention; do not connect 5 V to a physical ESP32 ADC. Timing uses simulation time and includes sampling and filtering delay. This is not a medical device or clinical advice.
