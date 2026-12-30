# RoadSense hardware integration guide

## Recommended build from scratch

Start with equipment already requested for the project:

- **Laptop:** run the current YOLO pothole model, the event API, SQLite history, and local dashboard.
- **Camera:** first use the supplied video and a USB webcam. Add the Pi Camera V2 only after choosing the board that will run inference.
- **Sensor controller:** use one ESP32-S2 development board for the first hardware link. Keep the second board for a later GPS or second-sensor experiment.
- **Water demonstration:** use a digital level switch that accepts 3.3 V logic. The supplied example firmware is written for a simple active-high/active-low output and defaults to the DFRobot SEN0715-type non-contact level sensor.
- **Response:** begin with one external LED. Add a buzzer only after verifying its voltage/current and using a transistor or driver when needed.
- **Vehicle:** do not connect this prototype to real steering, throttle, or brakes. A toy-car experiment is a separate closed-track stage with a physical power cut-off and human supervision.

There is no need to buy an edge computer before the laptop workflow is stable. The Jetson Nano is a later compatibility experiment: NVIDIA’s JetPack 4.6 materials describe the Nano path with L4T 32.6.1 and an Ubuntu 18.04-based system. Check the exact Python, PyTorch, Ultralytics, and camera versions before installing this project there. The Raspberry Pi 5 can be evaluated later as a Linux host; measure its real frame rate rather than borrowing the Colab GPU result.

Useful hardware references:

- [Espressif ESP32-S2-DevKitC-1 guide and pin table](https://docs.espressif.com/projects/esp-dev-kits/en/latest/esp32s2/esp32-s2-devkitc-1/user_guide.html)
- [DFRobot SEN0715 non-contact level sensor](https://wiki.dfrobot.com/sen0715/)
- [NVIDIA JetPack 4.6 release notes](https://developer.nvidia.com/embedded/jetpack-sdk-46)
- [Raspberry Pi 5 product brief](https://pip-assets.raspberrypi.com/categories/892-raspberry-pi-5/documents/RP-008348-DS-10-raspberry-pi-5-product-brief.pdf)

## System layout

    USB camera / video ──> laptop YOLO model ──> risk engine + SQLite
                                                  ├──> local dashboard and map
    level sensor ──> ESP32-S2 ──private Wi-Fi─────┘
    dashboard / local event ──> simulated alert outbox

The Vercel website is a static showcase. The API and sensor dashboard run on the laptop, inside your private network.

## Bench wiring for ESP32-S2-DevKitC-1

The example sketch is in firmware/esp32_water_level_demo. It uses GPIO4 for the sensor signal and GPIO15 for the external LED on an ESP32-S2-DevKitC-1. Confirm those labels against your exact board before connecting anything.

| Part | Connect to | Notes |
| --- | --- | --- |
| Level sensor VCC | ESP32 3V3 | Use a model rated for 3.3 V operation. |
| Level sensor GND | ESP32 GND | Share ground. |
| Level sensor OUT | ESP32 GPIO4 | The example expects a digital 3.3 V-safe output. |
| ESP32 GPIO15 | 220–330 ohm resistor, then LED anode | LED cathode goes to GND. |
| ESP32 USB | Laptop USB data port | Powers and programs the board. |

Power the board off while wiring. Never feed 5 V into an ESP32 GPIO. The selected DFRobot SEN0715 documentation lists a 3.3–5 V supply range and high/low output. Power it at 3.3 V for this example and confirm the output polarity on the serial monitor before relying on SENSOR_ACTIVE_LOW. If your requisitioned “optical level sensor” is a different module, inspect its exact model and output voltage first; do not connect an unknown 5 V or analog output directly to an ESP32 pin.

Place the sensor on the outside wall of a non-metal container at one known height. A single switch means “liquid reached this point”; it does not measure the depth or spread of water across a road. This is a tabletop demonstration, not a road-flood sensor. Keep the sensor and water tray away from powered boards and the laptop.

## Board and laptop software

1. Install Arduino IDE and the Espressif Arduino-ESP32 board package.
2. Connect the ESP32-S2 with a data-capable USB cable and select the exact board and port.
3. Copy config.example.h to config.h in the sketch folder. Fill in Wi-Fi name/password, the API token, laptop IPv4 URL, segment label, and test location.
4. Upload the sketch and open Serial Monitor at 115200 baud.
5. For the local-only laptop check, start the API like this:

    python ./roadsense_pipeline.py serve --host 127.0.0.1 --port 8765

6. Open http://127.0.0.1:8765/dashboard. Use the manual event form once to confirm the dashboard and database.
7. For ESP32 access, both devices must join the same private Wi-Fi. Run the API in protected LAN mode:

    $bytes = New-Object byte[] 32
    [Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($bytes)
    $token = [Convert]::ToBase64String($bytes)
    $env:ROADSENSE_API_TOKEN = $token
    Write-Output $token
    python ./roadsense_pipeline.py serve --host 0.0.0.0 --port 8765

8. Copy that token into config.h and the dashboard token field. Do not commit config.h, post the token in screenshots, use a guest Wi-Fi that isolates devices, or expose this server through router port-forwarding.
9. Find the laptop’s private Wi-Fi IPv4 address with ipconfig. Set the board URL to http://LAPTOP-IP:8765/api/v1/events, replacing LAPTOP-IP with that address. Do not use 127.0.0.1 on the ESP32; that would point back to the ESP32.
10. If Windows Firewall asks, allow Python for private networks only. Open the dashboard from the laptop or another device as http://LAPTOP-IP:8765/dashboard and enter the same token.

The firmware waits for four consecutive wet readings before switching on the LED and posting an event. It retries a wet event after the configured interval. The event uses severity 0.75 and hand-entered exposure/environment defaults, so treat its score as a demo value until the sensor and risk inputs are calibrated. No motor command is produced.

## First verification steps

1. With the sensor dry, check the Serial Monitor and keep the LED off.
2. Touch the sensor’s detection point to water or attach it to a container with water below that point.
3. Raise water to that point and confirm the board sees the wet state. If it is reversed, change SENSOR_ACTIVE_LOW and upload again.
4. Confirm the LED turns on.
5. Confirm the Serial Monitor reports an HTTP 201 or 200 response.
6. Confirm the event appears in the local dashboard with source esp32_level_sensor_demo.
7. Generate the event map from the dashboard after an event exists.

Write a tiny calibration record: sensor model, mounting height, dry/wet state, raw logic, time to trigger, Wi-Fi status, and API response. Repeat at least five times before describing the sensor as stable.

## Add other requested components in this order

### GPS

Keep the bench demo’s coordinates explicitly labeled as a test location. Later, connect the GPS module to a second UART on the ESP32-S2 and add its coordinates/accuracy to each event. Verify its UART voltage, baud rate, antenna view, and cold-start behavior from the exact module datasheet. Do not map a noisy or stale fix as a confirmed road position.

### IMU / vibration sensor

A vibration/IMU report can help mark an impact after the car crosses a bump. It cannot warn before the impact on its own. Mount it firmly, record speed and mounting position, and correlate it with camera detections.

### Ultrasonic sensor

Use it for a separate tabletop distance or toy-car obstacle demonstration. It does not identify potholes or measure road-water depth. Some ultrasonic modules emit 5 V on Echo; check the datasheet and add a level shifter/divider before connecting such an output to an ESP32 input.

### Camera and edge computer

Keep the model on the laptop while building the data and sensor path. If moving to Raspberry Pi 5 or Jetson Nano, freeze the exact OS and package versions first, then measure FPS, temperature, dropped frames, and latency on that board. The current Colab/T4 speed is not an edge-device benchmark.

### Toy car

Only after the dashboard and bench sensing are repeatable, a separate closed-track toy-car experiment can be planned. Add a dedicated motor driver, a physical power disconnect, low speed, a fenced clear track, and a human operator. Start with a warning LED or buzzer. Do not let this vision model autonomously steer around a hazard; it has no lane-free-space estimate, depth estimate, vehicle dynamics model, or safety validation.

### GSM and government reports

Keep notifications in the local outbox for a human to inspect. A GSM module can later send a test message to a phone your team controls. Government reporting needs an approved receiving endpoint, a review process, and permission; the project currently sends nothing to an authority.

## Troubleshooting

| Symptom | Check |
| --- | --- |
| ESP32 keeps failing to connect | Confirm the Wi-Fi is 2.4 GHz, the credentials are correct, and the laptop and board share a network. |
| HTTP status 401 | The token in config.h and the laptop process environment do not match. Restart the API after setting the token. |
| Connection refused / timeout | Use the laptop’s Wi-Fi IPv4 address, bind the API to 0.0.0.0, and check private-profile firewall access. |
| Event appears at 0,0 | Fill in non-placeholder bench coordinates in config.h. |
| LED state is backwards | Change SENSOR_ACTIVE_LOW and upload again. |
| Sensor never changes | Check the module model, output type, supply voltage, wiring, container material, and sensor-to-container contact. |
| Dashboard says API offline | Keep the Python serve process open and use the same host and port in the browser. |
| Map creation fails | Install the Python requirements, make sure at least one event exists, and check the console for a Folium error. |


