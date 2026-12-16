# Prosthetic rehabilitation monitoring — architecture from the diagram

This runnable demonstration follows the components and arrows in the supplied image. The image itself is labelled **IoT Level-4**; level-six definitions vary by syllabus. It has multiple independent monitoring nodes, local analysis, a REST service, database, analytics, and an observer app. Here the central service runs **locally** to make it testable; it is not yet a deployed cloud service.

```text
NODE 1                                      CENTRAL SYSTEM
3 simulated force sensors → ESP32 analysis ─┐
                                             ├─ REST POST → service → SQLite database
NODE 2                                       │                  ↕             ↕
3 simulated force sensors → ESP32 analysis ─┘              observer app ↔ analytics
         LEDs and serial monitor: local observer            (HTTP GET)
```

| Diagram block | Implementation |
| --- | --- |
| Device and resource | Three `force` custom chip models with sensor output per node |
| Controller service | ESP32 sketch reads, filters, times and analyzes each sensor; publishes via REST |
| Local observer | Red/green LEDs and Wokwi serial monitor |
| REST service | `collector.py`: POST `/api/readings`, GET `/api/latest` and `/api/analytics` |
| Database | SQLite file `rehab_demo.sqlite3`, created next to the service |
| Analytics | Server calculates average and maximum force, received-reading counts and percentage of received readings in overload for each node/sensor |
| App / central observer | Browser dashboard and CSV export |

## Before starting

You need Python 3, a Wokwi account, and the **Wokwi private IoT gateway**. Wokwi's public gateway cannot reach a service running on your computer. The private gateway is a paid Wokwi feature; see [Wokwi's gateway instructions](https://docs.wokwi.com/guides/esp32-wifi). Alternatively, the [previous MQTT version](../level6/README.md) works with Wokwi's public gateway but communicates using MQTT rather than direct REST.

Wokwi does not support multiple microcontrollers in one simulation, so use separate projects or duplicate the same project and run both. Each is an independent node.

## 1. Start the central system

Open PowerShell in this `diagram-architecture` folder and run:

```powershell
python collector.py
```

Open [http://127.0.0.1:8080/](http://127.0.0.1:8080/) on the same computer. The service uses only Python's standard library. Leave the terminal open. Stop it with Ctrl+C. The database is kept between runs.

Install and start the Wokwi private gateway, then in **each Wokwi project** press F1 and choose **Enable Private Wokwi IoT Gateway**. The node uses `http://host.wokwi.internal:8080/api/readings`, which reaches the service on the same computer as the gateway. The gateway documentation describes installation and this hostname. If you change the service port with `python collector.py --port 8081`, also change the port in the sketch URL.

## 2. Create node 1 in Wokwi

1. Open [a new Wokwi ESP32 project](https://wokwi.com/projects/new/esp32).
2. Replace `sketch.ino` and `diagram.json` with the corresponding files from this folder.
3. Click the blue **+** button in the diagram and choose **Custom Chip**. Name it `force`, select C, and create it. Replace the generated `force.chip.c` and `force.chip.json` with the matching files in this folder. Paste `diagram.json` again if creating the chip added an extra instance; the finished diagram contains exactly three sensor chips.
4. Leave `NODE_ID` as `node-1`, save, enable the private gateway, and start the simulation. No external Arduino libraries are required. Open the serial monitor to see each sensor's JSON and REST response code; `201` means the service accepted that reading.
5. Click each custom chip while running to change its force slider. From top to bottom they represent thumb, index, and palm. These are explicitly simulated force-output models; no physical sensor is connected.

## 3. Create node 2 and observe

Duplicate the Wokwi project or repeat the setup in another project. Change `NODE_ID` to `node-2`, enable its private gateway and start it in another browser tab. The dashboard should show six rows once both nodes send data. Adjust the sensors independently; the local red LED switches on at 80% force and the green LED indicates no overload.

To demonstrate timing, raise node 1's thumb above 20%, wait a few seconds, then lower it below 12%. Its current hold becomes its last hold; total hold and contact count track that sensor independently. Try a different sensor on node 2 at the same time. The dashboard automatically refreshes; check **Received UTC** because a disconnected node's last value remains visible. The CSV link exports all received records.

## Data and limitations

Sensor thresholds are illustrative. Values are simulated percentages, not calibrated newtons. The models simulate sensor outputs, not FSR resistance, hysteresis or the real interface circuit. The virtual analog output uses Wokwi's virtual 0–5 V ADC convention; physical ESP32 inputs must remain within their electrical ratings. Durations use simulation uptime, not wall-clock time, and a new random boot ID identifies a restart. Network requests can block sampling for seconds, so timing is approximate. Offline readings are not queued; the database contains only accepted messages while the server is running. The average and overload percentage are calculated over received samples, not weighted by time or a clinical score.

The HTTP service listens on loopback, uses no authentication or encryption, and is designed only for synthetic data. Do not expose it to the internet or use real patient information. A real cloud deployment needs authenticated encrypted transport, identity and access control, protected database and audit logs, reliable delivery, sensor calibration and clinical validation. This is not a medical device or treatment recommendation.
