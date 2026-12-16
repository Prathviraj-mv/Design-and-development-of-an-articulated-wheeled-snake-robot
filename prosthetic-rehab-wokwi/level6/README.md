# Level 6 prosthetic force monitoring — Wokwi demonstration

This version has **multiple independent ESP32 nodes**, each with three interactive custom force-sensor models; a shared internet MQTT broker; a collector; SQLite storage; analytics; and a local observer dashboard with CSV export. The collector and database run on your computer in this demo. For a cloud deployment, host the collector/database/dashboard on a reachable server with appropriate security; the current system is a level-six architecture demonstration, not a deployed cloud medical service.

```text
Wokwi node 1: thumb / index / palm ─┐
                                  ├─ MQTT broker ─ collector ─ SQLite ─ dashboard / CSV
Wokwi node 2: thumb / index / palm ─┘              (receives and timestamps each reading)
```

Wokwi cannot simulate multiple microcontrollers in one project. Create and run two separate projects/tabs, following the steps below. Each is a separate independent node. Wokwi's public internet gateway is sufficient for the public MQTT broker; a private Wokwi gateway is only needed when connecting the simulations directly to a local broker. Wokwi documents this limitation at https://docs.wokwi.com/faq#how-do-i-use-multiple-microcontrollers-in-a-single-project.

## 1. Create the first sensor node

1. Go to https://wokwi.com/projects/new/esp32. Paste this folder's `sketch.ino`, `diagram.json`, and `libraries.txt` into the corresponding project files. Use the file menu to add `libraries.txt` if needed.
2. To create the custom sensor files, click the blue **+** in the diagram and choose **Custom Chip**. Name it `force`, choose C, and create it. Open the new `force.chip.c` and `force.chip.json` tabs and replace their contents with the matching files from this folder. If you created the chip after pasting `diagram.json`, paste `diagram.json` again so the diagram contains exactly three sensor instances. Save the project.
3. In the sketch, replace `change-this-random-id` with a unique group such as `demo-a73b19`; use letters, digits, underscores or hyphens, maximum 40 characters. Keep `NODE_ID` as `node-1`. Do not use a real patient name or identifier.
4. Start the simulation. Click each of the three custom chip blocks (top = thumb, middle = index, bottom = palm) and move its **Applied force** slider while the simulation is running. The slider controls an idealized sensor-output signal; the blocks are custom models, not physical FSR circuitry. The red LED lights if any filtered force is 80% or more. The serial monitor shows JSON for each sensor approximately every two simulated seconds.

## 2. Add a second independent node

Duplicate the Wokwi project or repeat step 1 in a new project. Keep the same `GROUP` and change `NODE_ID` to `node-2`. Run both projects in separate browser tabs, with both simulations started. Each publishes three channels to the same topic. Additional nodes use their own distinct node IDs.

## 3. Start the collector and observer dashboard

Install Python 3, open PowerShell in this folder, then run:

```powershell
python -m pip install -r requirements.txt
python collector.py --group demo-a73b19
```

Replace `demo-a73b19` with the exact group used in both sketches. Open http://127.0.0.1:8080/ on the same computer. Within several seconds of both nodes connecting and publishing, the dashboard should show six rows. Use **Download all stored readings as CSV** for the history. Stop the collector with Ctrl+C; readings remain in `rehab_demo.sqlite3` for the next run. Use a different port with `--port 8081` if needed. To start a fresh demo history, stop the collector and rename or remove that database file.

## 4. Demonstrate per-sensor timing

1. Start with each sensor at 0%. Increase node 1's thumb slider above 20% and wait at least a few seconds. Its **Current hold** increases. `contact_count` increments when contact begins.
2. Lower the slider below 12%. The duration becomes **Last hold**; **Total hold** adds all completed holds plus the ongoing hold if any. Each sensor maintains these values independently. Adjust node 2's index sensor to show simultaneous measurements from a different node.
3. Raise a sensor past 80% to show an alert. The dashboard displays the latest received state, so check **Received UTC** for stale nodes; an old alert may remain visible after a node disconnects. Every stored row has collector-received UTC plus node uptime and a random boot identifier to distinguish simulated restarts. Uptime and contact durations measure simulation time, which can differ from real wall time if Wokwi runs slowly. No clock synchronization is assumed.

The sensor's filtered readings use 20% contact-on and 12% contact-off thresholds to reduce chatter. These are demonstration settings, not clinically established thresholds. Force is in simulated percent, not newtons. Timing is approximate due to 50 ms sampling and possible network reconnection pauses; data is published every two simulated seconds, so short contacts may be represented by cumulative counters rather than a captured active state. Counts reset at node reboot; boot ID helps separate sessions. Data lost while disconnected is not queued. SQLite stores data received by the running collector only; the public broker does not guarantee delivery.

## What is simulated and what would be needed in practice

The custom `force` chip provides an interactive 0–100% force-like signal to an ADC. It is an idealized output model: it does not model an FSR's nonlinear resistance, mechanical behavior, hysteresis, calibration or a real voltage divider. Wokwi's virtual analog API uses a 0–5 V virtual ADC reference; do not connect 5 V to an ESP32 ADC in physical hardware. To build real nodes, select physical FSRs, use safe 3.3 V voltage dividers and calibrated ADC conversion, and validate sensor placement and timing with qualified practitioners.

The MQTT broker and Wokwi public gateway are public and unencrypted, and the dashboard has no authentication. Use **synthetic data only**: no real patients, names or identifiers. Real deployment requires private authenticated TLS, access controls, consent, secure storage, audit logs, reliable delivery, clinically validated calibration and safety design. This demo does not control a prosthesis or provide medical advice.

The architecture follows the common level-six pattern of multiple independent end nodes, central communication, storage, analytics and observer application. The dashboard currently calculates counts of nodes, sensors and active alerts, and shows per-sensor peak and contact statistics computed at the edge; it does not implement advanced clinical or population-level analysis. IoT level terminology varies by curriculum.
