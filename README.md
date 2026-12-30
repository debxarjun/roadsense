# RoadSense AI — working software upgrade

This is a safer, more traceable next version of your current RoadSense demo. It keeps your trained pothole model and risk formula, then adds video/webcam inference, persistent event history, a local operator dashboard, a hardware-friendly event API, map output, an ESP32-S2 level-sensor example, and a simulated alert queue.

The downloadable ZIP includes your `best.pt` weights and the supplied sample frames. The public GitHub repository contains source, docs, and the static demo page; it intentionally excludes the model binary and road-frame files. For a local inference run from a GitHub checkout, add `best.pt` and your own images locally.

## What works in this package

- Run the existing YOLO pothole model on the images listed in `camera_locations.csv`.
- Compute severity from detection count, box area, and mean confidence. This is still a 2D proxy, not a measured pothole depth.
- Combine severity, exposure, environment, and trend with the project weights: `0.35, 0.25, 0.20, 0.20`.
- Build a risk-colored HTML map and annotated images. Each annotated frame includes a RoadSense model-count footer so a box already present in an input photo is not confused with a new model detection.
- Store events in SQLite and append image-level results to CSV. The database retains prior observations so the trend term can change between runs.
- Accept sensor/software events through a local JSON API. Pothole is the only trained visual class. Other hazard names are accepted as reports from future sensors or software, not claimed as computer-vision detections.
- Process a saved video or webcam with the new watch command. Events are opt-in, location-tagged by the operator, and rate-limited.
- Serve a same-origin local dashboard at /dashboard. It lists history, supports a manual bench event, and can generate a protected local event map.
- Send one debounced water-level event from the ESP32-S2 demo firmware to the laptop. The example response is an LED only.
- Write moderate/high risk records to `alerts_outbox.jsonl` as a **simulation**. No government message, SMS, or vehicle command is sent.
- Provide a static Vercel project page and clearly marked sample map. The cloud page does not run the Python detector or the local sensor API.

For the student-friendly bring-up path, start with [START_HERE.md](START_HERE.md). For pin wiring and the private-network setup, see [HARDWARE_GUIDE.md](HARDWARE_GUIDE.md).

## Quick start on Windows

Open PowerShell in this folder. Python 3.11 or 3.12 is recommended for the Windows ML package stack. Ultralytics is pinned to 8.4.157, the version listed in your training handoff.

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

Run the sample frames with the included `best.pt`:

```powershell
python roadsense_pipeline.py analyze --images sample_data/field_images --weights best.pt --cameras camera_locations.csv --conf 0.30
```

Then open `roadsense_live_map.html` in a browser. The map uses Esri tiles and needs internet access to show the background map. The detections, event history, annotated images, and CSV files are local.

To annotate the supplied video or a USB webcam, see [START_HERE.md](START_HERE.md). To start the local dashboard and sensor API:

```powershell
python roadsense_pipeline.py serve --host 127.0.0.1 --port 8765
```

Then open `http://127.0.0.1:8765/dashboard`. Use host `0.0.0.0` only for a private-LAN ESP32 connection, after setting `ROADSENSE_API_TOKEN` as described in the hardware guide.

Expected generated files:

- `roadsense_live_map.html` — map for the latest run
- `annotated/` — frames marked with boxes and the RoadSense model count
- `detections_log.csv` — append-only image results
- `events.csv` — exported event history
- `roadsense_events.sqlite` — durable trend/event database
- `alerts_outbox.jsonl` — local simulation queue for risk scores at least 40%

Do not delete the SQLite database between normal runs; trend needs earlier observations. To make a clean demo, move the database and generated outputs to a backup folder yourself, then rerun.

## Camera locations

`camera_locations.csv` maps each input image to a segment and coordinate. It uses demo locations from the files you supplied. Replace each row with a location that actually matches your own image before presenting it as a real detection. `exposure` and `environment` are normalized estimates from 0 to 1 and remain manually supplied in this prototype.

For new photos, add rows to the CSV. Example:

```csv
image,segment,lat,lon,exposure,environment
evening_01.jpg,Test road segment 1,12.8406,80.1534,0.60,0.75
```

## Confidence threshold and the `frame_02` mismatch

The provided `field_images/frame_02.jpg` already has the blue “pothole 0.77” graphic inside the source pixels. Its `_det` image looks the same because the original graphic stays visible even when the detector returns zero boxes. This is a pre-annotated sample frame, so do not use it as proof of a current model detection.

The new default recommendation is `--conf 0.30`, matching the handoff’s next experiment. A lower threshold can find more potholes but can also create more false alarms. Compare runs at 0.30 and 0.50 on the same photos and inspect the raw photos, annotated outputs, and CSV counts. Keep the actual threshold in your demo notes.

## Hardware event API

Start on the laptop first:

```powershell
python roadsense_pipeline.py serve --host 127.0.0.1 --port 8765
```

Check the health endpoint in a second PowerShell window:

```powershell
Invoke-RestMethod http://127.0.0.1:8765/health
```

Send a sensor or simulated event:

```powershell
$body = @{
  segment = 'Low-lying test junction'
  latitude = 12.8406
  longitude = 80.1534
  hazard = 'waterlogging'
  severity = 0.65
  exposure = 0.70
  environment = 0.90
  source = 'water_level_sensor_demo'
  evidence = @{ sensor = 'optical_level'; reading = 0.65; unit = 'normalized_demo' }
} | ConvertTo-Json -Depth 5
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8765/api/v1/events -ContentType 'application/json' -Body $body
```

After posting one or more events, ask the API to generate a map from the latest event for each segment/hazard:

```powershell
Invoke-RestMethod http://127.0.0.1:8765/api/v1/map
```

Open the returned `map_file` path in a browser. The API also supports `GET /api/v1/events?limit=100` for recent records.

Supported hazards: `pothole`, `waterlogging`, `fallen_tree`, `accident`, `debris`, `damaged_streetlight`, `pedestrian_congestion`, and `wrong_way_driving`. The API calculates trend from the database; callers provide severity, exposure, and environment in the range 0–1.

The default API only listens on the same laptop. A physical ESP32 cannot connect to `127.0.0.1` on the laptop. For a private lab-network demo, bind to the laptop’s LAN interface (or `0.0.0.0`) only after setting a bearer token at least 24 characters long:

```powershell
$env:ROADSENSE_API_TOKEN = 'use-a-long-random-demo-token-here-123456'
python roadsense_pipeline.py serve --host 0.0.0.0 --port 8765
```

The client must send `Authorization: Bearer <token>`. Keep the laptop firewall on, use a trusted private network, and do not expose the demo API to the public internet. Do not put a real token in source code or screenshots.

## What the scores mean

The risk score is a weighted **project heuristic**, not a calibrated probability of an accident:

`risk = 100 × (0.35×severity + 0.25×exposure + 0.20×environment + 0.20×trend)`

Trend is neutral (`0.5`) on a segment’s first event. Later it is `clip(0.5 + current severity − previous severity, 0, 1)`. Scores at 40 and 70 select moderate and high bands. The supplied weights are the team’s design choice and need validation against labeled road observations.

## Current project limits

- `best.pt` detects potholes only. Waterlogging, crowds, debris, trees, accidents, lights, and wrong-way driving are not detected by this model.
- There is no depth sensor fusion, real traffic feed, weather service, map-matched road graph, or verified GPS tagging in the supplied data.
- The trend is a simple difference between observations, not a trained accident-prediction model. Calling this “self-learning” would overstate what is implemented today.
- The map’s demo coordinates must be corrected for your own photos.
- The risk response and notification outbox are simulations. Do not connect this prototype to steering, braking, public traffic infrastructure, or an official government channel.
- The model metrics in your training artifacts are validation results, not proof of performance at night, in rain, on your road, or on an edge device.

## Suggested project sequence

1. Run the image pipeline on the supplied frames and compare confidence 0.30 with 0.50.
2. Replace demo coordinates with actual GPS readings and capture your own daylight/evening photos. Keep each original image untouched.
3. Demonstrate the API using a manually simulated water-level event. First connect the sensor to ESP32 and log stable readings; only then post normalized sensor events.
4. Show one non-driving response: a dashboard alert, LED, or buzzer on a bench. Keep steering/braking disconnected.
5. Collect labeled positive and negative images, measure false positives and missed detections, and only then consider retraining or adding hazard classes.
6. Add an authorized reporting destination only after the relevant authority provides an endpoint and your guide approves the data and workflow. Until then, export the local outbox for a human to review.

For the staged plan and evidence checklist through your next reviews, see [PROJECT_PLAN.md](PROJECT_PLAN.md). It uses dates from your handoff note, so confirm them with your course coordinator.

## Honest demo description

“RoadSense currently detects potholes from images, combines a severity estimate with manually supplied traffic/environment values and historical trend, and displays a risk score on a map. Sensor events can be posted to the local API. The response is a simulated warning; automatic driving control and official notifications are future work.”

