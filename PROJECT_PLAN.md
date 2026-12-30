# RoadSense project phases

## What this revision adds

The software now has source for a still-image pipeline, a video/webcam inference command, a local event API, a local monitoring dashboard, an ESP32-S2 digital level-sensor example, persistent SQLite history, CSV export, and map generation. The static Vercel page remains a showcase.

The new webcam, dashboard, network, and firmware paths still need to be brought up on your laptop and exact boards. The firmware has not been flashed to your hardware. The model’s supplied validation numbers are from its original training artifacts, not new RoadSense field results.

## Hardware plan from the handoff

The requisition list mentions a Jetson Nano 4GB, Raspberry Pi 5 kit, cameras, Arduino Uno, ESP32-S2 boards, ultrasonic/IMU/DHT11/level sensors, GPS/GSM, LEDs, buzzer, relay, and servos. Their issue status and exact module versions are unknown. This plan starts with the Windows laptop plus one ESP32-S2 and a bench level sensor; it does not assume the whole requisition has arrived.

## Phases

| Phase | Result | Current status | Proof to collect |
| --- | --- | --- | --- |
| 1. Laptop baseline | Still-image pothole detection, risk score, annotated images, SQLite history, map | Implemented in source; local run needs confirmation | One clean run, saved terminal output, CSV, original and annotated image |
| 2. Video path | Saved clip/webcam preview, annotated video, sampled-frame CSV | Implemented in source; actual camera speed needs measurement | Short clip, chosen confidence and stride, output video, FPS notes |
| 3. Local monitor | Dashboard shows events, summary counts, manual bench event, and generated map | Implemented in source; local API bring-up needs confirmation | Screenshot with demo label, database event, map opened locally |
| 4. Sensor bridge | ESP32-S2 reads a level switch, debounces it, lights an LED, and posts one event to the laptop | Example firmware and setup guide added; hardware-specific wiring/logic not confirmed | Wiring photo, five dry/wet cycles, Serial Monitor HTTP response, dashboard event |
| 5. Field context | GPS, IMU, and additional road context | Planned | GPS accuracy record; vibration mount and speed notes; no stale fixes |
| 6. Controlled response | One simulated warning/LED on a bench; optional later toy-car track study | LED example exists; no motor output implemented | Human-supervised closed-track report if a chassis is used |
| 7. Edge deployment | Run the same pipeline on an edge computer | Planned after software and sensor path | Exact OS/package set, FPS, temperature, dropped frames, power notes |
| 8. External reporting | Human-reviewed export and only later an approved endpoint | Local simulation outbox only | Written authorization and test recipient before any real message |

## Phase 1–4 bring-up sequence

### Step 1: Laptop

Follow START_HERE.md. Install the Python environment and run the supplied frames. Inspect the raw input and the new annotated output together. The supplied frame_02.jpg already contains a blue pothole label in its pixels, so that label alone does not show that the current model detected a pothole.

### Step 2: Video

Run the supplied video through the watch command, then try a USB camera. Keep the confidence threshold and stride fixed for each comparison. Write down the laptop model, camera, lighting, processed frame count, and observed speed. Do not cite the Colab T4 timing as laptop or edge-device speed.

### Step 3: Dashboard/API

Run the local service on 127.0.0.1 first. Open the dashboard, submit one manual event using a clearly named bench segment, and confirm that the history is saved. Only switch the service to 0.0.0.0 when the ESP32 needs private-LAN access and a bearer token is set.

### Step 4: ESP32-S2

Confirm the exact board revision and the liquid sensor’s output voltage. Wire only the level sensor and an LED. Test dry/wet logic before Wi-Fi. Then post an event to the laptop and confirm its segment, source, severity, and coordinates. One level switch is a fixed-level demonstration, not a calibrated road-water depth sensor.

## Model evaluation plan

The supplied original validation artifacts report precision 0.771, recall 0.641, mAP@50 0.735, and mAP@50–95 0.452. The same artifacts report about 14.6 ms per image on a Colab T4. Keep these values tied to the original validation set and GPU.

For the next honest comparison:

1. Gather your own road photos and safe-road negatives. Keep originals and separate train/test locations or capture sessions where possible.
2. Run the same image set at confidence 0.30 and 0.50.
3. Record per image: actual pothole present, model detection count, false positive, miss, and confidence.
4. Include daylight and evening separately. Label synthetically darkened images as a simulation.
5. Only retrain after reviewing the false positives and missed potholes. Keep a new model’s validation and test set separate from training.

## Review and team plan

The review dates in the supplied handoff list Review IV as 25–29 January 2027, Review V as 8–12 March 2027, and Review VI as 29 March–2 April 2027. Confirm the date, required evidence, and report template with your guide/coordinator.

Suggested owner split for a team of two or three:

- **Vision/data owner:** local photos, clean labels, threshold comparison, false-positive/miss table.
- **Embedded owner:** exact ESP32-S2 and sensor wiring, wet/dry calibration, GPS/IMU follow-up.
- **Integration/evidence owner:** local API, dashboard/map, event history, screenshots, and honest limitations.

For each review, bring one repeatable demo path and one concrete question for the guide. Mark each item done only after the matching evidence exists.

