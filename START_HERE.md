# RoadSense — start here

This is the shortest path from the files in this folder to a supervised end-to-end demo.

## The setup I recommend

Use the Windows laptop for the pothole model, event API, database, and dashboard. Use one ESP32-S2 for a bench water-level sensor and one LED. The laptop already has the Python model workflow, while the ESP32-S2 has Wi-Fi for sending sensor reports to the laptop. Keep the Raspberry Pi 5 and Jetson Nano for a later edge-computing experiment; first make the same demo work on the laptop.

    USB camera or saved video
              ↓
    Laptop: YOLO → risk score → SQLite → local dashboard/map
              ↑
    ESP32-S2: level sensor → private Wi-Fi → HTTP event API

The Vercel link is a public static showcase. The live model, SQLite database, sensor API, and operator dashboard run locally on your laptop.

## Phase 1 — install and run the laptop demo

1. Extract the RoadSense project folder somewhere convenient, for example C:/RoadSense.
2. Install Python 3.11 or 3.12. Open PowerShell in the extracted folder.
3. Make the environment and install the listed packages:

    py -3.11 -m venv .venv
    ./.venv/Scripts/Activate.ps1
    python -m pip install --upgrade pip
    python -m pip install -r requirements.txt

4. Run the supplied sample images:

    python ./roadsense_pipeline.py analyze --images sample_data/field_images --weights best.pt --cameras camera_locations.csv --conf 0.30

5. Open roadsense_live_map.html in a browser. The background map needs internet access.

The supplied coordinates are demonstration values. Replace them before describing an observation as a real road location.

## Phase 2 — run a video or webcam

For your saved pothole clip:

    python ./roadsense_pipeline.py watch --source "C:/Users/Debarjun/Downloads/roadsense/pothole_video.avi" --weights best.pt --conf 0.30 --display

For a USB webcam, use source 0:

    python ./roadsense_pipeline.py watch --source 0 --weights best.pt --conf 0.30 --display

The command writes roadsense_annotated.mp4 and video_detections.csv. It samples every third frame by default. Use --stride 1 for every frame if your laptop can keep up. This is a supervised preview; detection is not a steering command.

To save rate-limited demo events in SQLite and put them on a map, add --record-events and supply the actual demo location:

    python ./roadsense_pipeline.py watch --source 0 --weights best.pt --conf 0.30 --display --record-events --segment "Bench track" --latitude 12.8406 --longitude 80.1534

Replace the example coordinates with the test location. Do not use these example values as live GPS.

## Phase 3 — start the local dashboard

Open a second PowerShell window in C:/RoadSense, activate the same environment, and start the local API:

    ./.venv/Scripts/Activate.ps1
    python ./roadsense_pipeline.py serve --host 127.0.0.1 --port 8765

Open http://127.0.0.1:8765/dashboard. The dashboard polls the local API, lists recent events, and can submit a manual bench event. It does not send messages outside your laptop.

Useful endpoints:

- GET /health — service check
- GET /api/v1/events?limit=100 — recent history
- POST /api/v1/events — sensor or manual event
- GET /api/v1/map — generate a current local event map
- GET /api/v1/map.html — display the generated map

## Phase 4 — connect the ESP32-S2

Use one ESP32-S2-DevKitC-1, a 3.3V-compatible digital liquid-level switch, a breadboard, jumper wires, a USB data cable, and an external LED with a 220–330 ohm resistor. The example firmware is in firmware/esp32_water_level_demo.

1. First make sure the laptop and ESP32 can join the same private 2.4 GHz Wi-Fi. Guest networks may block device-to-device traffic.
2. Find the laptop Wi-Fi IPv4 address with ipconfig. Do not use 127.0.0.1 in the ESP32 configuration; that address means the ESP32 itself.
3. Generate a private demo token and start the API in LAN mode:

    $bytes = New-Object byte[] 32
    [Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($bytes)
    $token = [Convert]::ToBase64String($bytes)
    $env:ROADSENSE_API_TOKEN = $token
    Write-Output $token
    python ./roadsense_pipeline.py serve --host 0.0.0.0 --port 8765

4. Allow Python through Windows Defender Firewall for private networks only if Windows asks. Do not make a public-network rule or router port-forward.
5. Copy firmware/esp32_water_level_demo/config.example.h to config.h. Edit Wi-Fi, the laptop URL, the token, the segment label, and the bench coordinates. config.h is ignored by Git.
6. Open the .ino file in Arduino IDE, install/select the ESP32-S2 board support that matches the exact board, and select its USB port.
7. Upload and open Serial Monitor at 115200 baud. Enter the same token in the dashboard at http://LAPTOP-IP:8765/dashboard.
8. First test the sensor with a container at the bench. Confirm its wet/dry output and edit SENSOR_ACTIVE_LOW if its logic is reversed. The ESP32-S2 example pin choices apply to ESP32-S2-DevKitC-1; check your board label before wiring.

Use the pin table in HARDWARE_GUIDE.md for the example wiring. Keep water and the powered laptop/board separated. The sensor report uses a fixed example severity because one level switch measures only whether water reached its mounting point, not road-water depth.

## What to demonstrate at your next review

- A still-image run with confidence threshold recorded.
- A short saved video or webcam run with the annotated output.
- Dashboard event history and one manually entered bench event.
- ESP32 Serial Monitor showing a sensor report accepted by the laptop API.
- A photo of the wiring and a small wet/dry calibration table.
- A sentence saying that the alert is simulated and no vehicle or public system is controlled.

## Limits that remain

- The trained model detects potholes only.
- Waterlogging in this firmware is a bench level-switch demonstration, not roadway flood-depth measurement.
- GPS coordinates in the firmware are manually configured until you connect and validate a GPS module.
- The risk formula is a team-designed score, not an accident probability.
- Nothing in this project steers a real car, brakes, changes traffic signals, or sends reports to a government agency.
- Edge-board speed, night performance, rain performance, and real-road hardware behavior still need measurement.

See HARDWARE_GUIDE.md for wiring and the API/network details.


