# RoadSense hardware integration guide

This roadmap uses the parts named in your handoff: cameras, Jetson/Raspberry Pi, Arduino/ESP32, ultrasonic and liquid-level sensors, IMU/vibration sensor, GPS, LEDs, buzzer, and GSM. Confirm the exact board/module revisions and voltage levels before wiring; the names alone do not determine pinout or electrical compatibility.

## System shape

```text
Camera ──> edge computer ──> pothole model ──┐
                                              ├─> risk engine + SQLite ─> map / demo alert
Water-level / IMU / GPS ──> ESP32 or Arduino ─┘                 └─> reviewed report export
```

### Build in this order

1. **Camera-only proof:** run the laptop pipeline on still images. Use an original photo without painted labels, and confirm that the model count/footer matches the CSV row.
2. **One sensor proof:** connect one sensor to an ESP32/Arduino, print stable readings to serial, and document its unit and calibration. Do not send values into the API until you can explain what 0 and 1 mean.
3. **Sensor-to-software demo:** convert the calibrated reading to a normalized value and send a JSON event to the laptop API over a trusted private network. Keep it labeled `demo` until field-calibrated.
4. **GPS attachment:** attach latitude/longitude and timestamp to the event. Test outdoors and compare against a phone map. A camera site typed into CSV is not live GPS.
5. **Bench response:** let the software show an alert and optionally drive an LED/buzzer through a correctly rated driver. This demonstrates a response without controlling a moving vehicle.
6. **Edge deployment:** only after laptop behavior is stable, check whether the chosen edge board can install the matching Python, PyTorch/Ultralytics, and camera stack. Measure its own FPS, power, temperature, and dropped frames; the Colab GPU number is not an edge-device result.

## Sensor notes

- **Waterlogging:** an optical liquid-level sensor can report water at its mounting point. It does not measure the depth of water across the whole road. Mount it at a fixed known height and calibrate wet/dry thresholds.
- **IMU/vibration:** an impact signal can flag that the vehicle has already crossed a bump. It can complement camera detection and help confirm a location, but it is not an advance detector by itself. Record speed and mount position when evaluating it.
- **Ultrasonic:** useful for distance demonstrations; readings can be unreliable in rain, at angles, or on irregular surfaces. Do not infer road hazard type from one reading alone.
- **GPS:** expect measurement noise. Store timestamp, accuracy if available, and source. Do not present a single noisy coordinate as a surveyed road location.
- **GSM:** use later for a controlled SMS demo to a phone that your team owns and has agreed to receive it. It does not create authority to send public reports to a government department.

## What not to connect

- Do not connect the prototype to a real car’s steering, throttle, or brakes. The current model has no distance-to-hazard estimate, lane-free-space check, vehicle dynamics model, or safety validation.
- Do not attach an SG90 servo to real steering. If you want to demonstrate lane avoidance, use a small toy-car/track with a physical emergency stop and a human supervising it; treat it as a separate closed-track experiment.
- Do not alter public traffic signals. Keep any signal-response demonstration on an isolated LED mockup.
- Keep hardware outputs fail-safe: loss of Wi-Fi, process crash, bad GPS, invalid sensor data, or missing camera input should result in **no motion command**.

## Review evidence to collect

- A wiring diagram with board/module names, supply voltage, ground, and signal pins.
- Sensor calibration table (raw value, known condition, normalized value, repeated readings).
- Timestamped camera frame, sensor reading, API event, risk breakdown, map marker, and the simulated alert for the same event.
- Daylight/evening detection counts, including false positives on safe road surfaces and missed hazards.
- Edge FPS and temperature if you later deploy to an edge computer.
- A short limitations statement: tested on what hardware, with which sensor, in what conditions, and what remains untested.

