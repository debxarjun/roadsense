# RoadSense build plan

This plan follows the dates and milestones written in the handoff note you supplied. Confirm the dates and review expectations with your guide/coordinator, especially because Review III feedback was not included in the files.

## Current honest status

| Module | Status from supplied project files | Next proof |
| --- | --- | --- |
| Pothole model | Trained; validation artifacts supplied | Compare on your own unmarked road photos at 0.30 and 0.50 |
| Image pipeline and map | Existing version partly checked; this package adds traceable storage, API, and model-count footer | Run on sample frames, then review raw/annotated images and CSV rows |
| Risk score | Formula exists; weights are hand-chosen | Explain formula and show a worked example; do not call it accident probability |
| Historical trend | Simple severity difference | Run two observations for the same segment and show the change |
| Waterlogging and crowding | No detector supplied; API accepts sensor/software event reports | Demonstrate one manually simulated event, then integrate a calibrated sensor |
| Driver or signal response | No hardware response supplied | Show the text advisory or isolated LED/buzzer only |
| Government notification | No official endpoint or authorization supplied | Keep local outbox and review/export it manually |
| Self-learning | Not implemented | Add outcome labels and evaluate a trained update only after reliable data collection |

## Before Review IV — target: 25–29 January 2027 (from handoff)

1. Install and run the new package with the supplied sample data.
2. Compare confidence thresholds 0.30 and 0.50 on the same images. Make a small evidence table with image, model count, confidence, and whether the result is correct.
3. Capture a clean set of your own photos: potholes and safe roads, daylight and evening. Preserve originals; avoid screenshots with boxes already drawn on them.
4. Update camera coordinates from GPS or label them clearly as demo locations.
5. Show the risk breakdown for one segment across two observations so trend is visible.
6. Bring up one sensor on the bench, document calibration, and send a sensor event through the API. Keep it separate from the YOLO result.
7. Demonstrate one simulated response (map advisory, LED, or buzzer). No steering/braking integration.
8. Make a module-status sheet: done, in progress, pending, owner, and proof. Ask your guide what should count as “about 50% integrated.”

## Between Review IV and Review V — target: 8–12 March 2027 (from handoff)

- Gather and label more local pothole and no-pothole examples. Review false positives and missed hazards before changing the model.
- Test lighting and weather separately. Describe synthetic darkness as a simulation; do not claim real night performance without real night images.
- Add a sensor-backed waterlogging report if calibration is stable. Keep pedestrian congestion as future CV work unless a dataset/model is actually trained.
- Test the event API on the project’s own private Wi-Fi and record a demo trace. Keep the token out of screenshots and source files.
- Measure the chosen edge board directly if available; do not reuse Colab GPU timing as hardware timing.
- Freeze the review demo path and collect repeatable screenshots/logs from the same steps.

## Review VI / final report — target: 29 March–2 April 2027 (from handoff)

- Demonstrate the working slice end to end: sensor/camera input → event → score → map → simulated response.
- Report results and limitations honestly: data source, sample count, threshold, precision/recall if re-evaluated, false alarms, latency, hardware, lighting, and network conditions.
- Show what is actually implemented separately from planned city-scale features.
- Ask the coordinator for the report template and citation rules before drafting the final version.

## Team task split (adapt names with your teammates)

- **Vision and data owner:** clean photo collection, labels, threshold comparison, model evaluation.
- **Embedded owner:** sensor wiring, calibration, GPS, serial/Wi-Fi event posting, bench LED/buzzer.
- **Integration and evidence owner:** Python pipeline, map, event logs, repeatable demo steps, report of limitations.

With a two-person team, combine integration/evidence with one of the technical roles and write down who owns each deliverable. Meet your guide on the required weekly day in the course rules you were given, and bring one concrete demo plus one question each time.

