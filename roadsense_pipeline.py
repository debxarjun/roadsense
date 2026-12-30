"""RoadSense image pipeline and local event API.

Examples:
  python roadsense_pipeline.py analyze --images sample_data/field_images --weights best.pt --cameras camera_locations.csv
  python roadsense_pipeline.py serve --host 127.0.0.1 --port 8765
"""

from __future__ import annotations

import argparse
import base64
import csv
import html
import io
import json
import os
import sys
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from PIL import Image, ImageDraw

from roadsense_core import HAZARDS, compute_risk, driver_advisory, risk_band, severity_from_boxes, trend_score, unit
from roadsense_store import EventStore, utc_now

IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}
LOG_FIELDS = [
    "timestamp", "run_id", "event_id", "image", "segment", "hazard", "detections",
    "box_area_pct", "mean_confidence", "severity", "exposure", "environment", "trend", "risk",
]


def read_cameras(path: Path) -> list[dict]:
    required = {"image", "segment", "lat", "lon", "exposure", "environment"}
    if not path.exists():
        raise FileNotFoundError(f"Camera file not found: {path}")
    with path.open(newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        missing = required - set(reader.fieldnames or [])
        if missing:
            raise ValueError(f"Camera CSV is missing columns: {', '.join(sorted(missing))}")
        rows = []
        for row in reader:
            lat, lon = float(row["lat"]), float(row["lon"])
            if not -90 <= lat <= 90 or not -180 <= lon <= 180:
                raise ValueError(f"Invalid coordinates for {row['image']}")
            rows.append({
                "image": row["image"].strip(), "segment": row["segment"].strip(),
                "latitude": lat, "longitude": lon,
                "exposure": unit(row["exposure"], "exposure"),
                "environment": unit(row["environment"], "environment"),
            })
    if not rows:
        raise ValueError(f"No camera rows found in {path}")
    return rows


def model_detect(model, path: Path, confidence: float) -> tuple[list, list, int, int, Image.Image]:
    result = model.predict(source=str(path), conf=confidence, verbose=False)[0]
    height, width = result.orig_shape
    boxes = result.boxes.xyxy.cpu().numpy().tolist()
    confidences = result.boxes.conf.cpu().numpy().tolist()
    annotated = Image.fromarray(result.plot()[:, :, ::-1].copy())
    draw = ImageDraw.Draw(annotated)
    draw.rectangle((0, annotated.height - 34, annotated.width, annotated.height), fill=(18, 31, 48))
    draw.text((10, annotated.height - 27), f"RoadSense model count: {len(boxes)} | threshold: {confidence:.2f}", fill="white")
    return boxes, confidences, width, height, annotated


def thumbnail_data(image: Image.Image) -> str:
    thumb = image.copy()
    thumb.thumbnail((420, 300))
    buf = io.BytesIO()
    thumb.convert("RGB").save(buf, "JPEG", quality=78)
    return base64.b64encode(buf.getvalue()).decode("ascii")


def risk_color(risk: float) -> str:
    return "#dc2626" if risk >= 70 else "#f59e0b" if risk >= 40 else "#16a34a"


def make_map(events: list[dict], thumbnails: dict[str, str], destination: Path) -> None:
    try:
        import folium
    except ImportError as exc:
        raise RuntimeError("Map output needs Folium. Run: python -m pip install folium") from exc
    if not events:
        raise ValueError("No events to put on the map")
    latitudes = [e["latitude"] for e in events]
    longitudes = [e["longitude"] for e in events]
    map_view = folium.Map(
        location=[sum(latitudes) / len(latitudes), sum(longitudes) / len(longitudes)],
        tiles="https://server.arcgisonline.com/ArcGIS/rest/services/World_Street_Map/MapServer/tile/{z}/{y}/{x}",
        attr="Esri &mdash; Source: Esri, HERE, Garmin, USGS, NGA, EPA, USDA",
        control_scale=True,
    )
    for event in events:
        segment = html.escape(event["segment"])
        hazard = html.escape(event["hazard"].replace("_", " ").title())
        img = thumbnails.get(event["event_id"])
        image_html = f"<img src='data:image/jpeg;base64,{img}' width='300' alt='RoadSense annotated frame'><br>" if img else ""
        body = (
            f"<b>{segment}</b><br>Hazard: {hazard}<br>{image_html}"
            f"Risk: <b>{event['risk']:.1f}% ({risk_band(event['risk'])})</b><br>"
            f"Severity {event['severity']:.2f} | Exposure {event['exposure']:.2f}<br>"
            f"Environment {event['environment']:.2f} | Trend {event['trend']:.2f}<br>"
            f"{html.escape(event['advisory'])}<br><small>Response is simulated; no vehicle command or external notification was sent.</small>"
        )
        folium.CircleMarker(
            location=[event["latitude"], event["longitude"]], radius=13,
            color=risk_color(event["risk"]), fill=True, fill_color=risk_color(event["risk"]),
            fill_opacity=0.85, weight=2, popup=folium.Popup(body, max_width=400),
        ).add_to(map_view)
    map_view.fit_bounds([[a, b] for a, b in zip(latitudes, longitudes)], padding=(30, 30))
    destination.parent.mkdir(parents=True, exist_ok=True)
    map_view.save(str(destination))


def append_detection_log(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    new_file = not path.exists() or path.stat().st_size == 0
    with path.open("a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=LOG_FIELDS)
        if new_file:
            writer.writeheader()
        writer.writerows(rows)


def export_events(store: EventStore, path: Path) -> None:
    rows = store.all_events()
    fields = [
        "event_id", "timestamp", "segment", "latitude", "longitude", "hazard", "severity",
        "exposure", "environment", "trend", "risk", "confidence", "source", "advisory", "notification_status",
    ]
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({key: row.get(key, "") for key in fields})


def analyze(args) -> None:
    try:
        from ultralytics import YOLO
    except ImportError as exc:
        raise RuntimeError("YOLO needs Ultralytics. Run: python -m pip install ultralytics") from exc
    if not 0 < args.conf <= 1:
        raise ValueError("--conf must be greater than 0 and at most 1")
    image_dir = Path(args.images)
    weights = Path(args.weights)
    if not weights.exists():
        raise FileNotFoundError(f"Model weights not found: {weights}")
    camera_rows = read_cameras(Path(args.cameras))
    store = EventStore(args.db)
    model = YOLO(str(weights))
    annotated_dir = Path(args.annotated)
    annotated_dir.mkdir(parents=True, exist_ok=True)

    prepared = []
    for camera in camera_rows:
        image_path = image_dir / camera["image"]
        if image_path.suffix.lower() not in IMAGE_EXTENSIONS or not image_path.exists():
            print(f"Skip missing/unsupported image: {image_path}")
            continue
        boxes, confidences, width, height, annotated = model_detect(model, image_path, args.conf)
        severity, detail = severity_from_boxes(boxes, confidences, width, height)
        annotated_path = annotated_dir / f"{image_path.stem}_roadsense.jpg"
        annotated.save(annotated_path, quality=90)
        prepared.append({
            **camera, "image_path": image_path, "annotated_path": annotated_path,
            "boxes": boxes, "confidence_values": confidences, "severity": severity,
            "detail": detail, "thumb": thumbnail_data(annotated),
        })
    if not prepared:
        raise ValueError(f"No usable images were found in {image_dir}")

    grouped: dict[str, list[dict]] = {}
    for item in prepared:
        grouped.setdefault(item["segment"], []).append(item)

    run_id = str(uuid.uuid4())
    run_events, thumbs, log_rows = [], {}, []
    for segment, items in grouped.items():
        best = max(items, key=lambda item: item["severity"])
        hazard = "pothole"
        previous = store.latest_severity(segment, hazard)
        trend = trend_score(best["severity"], previous)
        risk = compute_risk(best["severity"], best["exposure"], best["environment"], trend)
        event_id = str(uuid.uuid4())
        event = {
            "event_id": event_id, "timestamp": utc_now(), "segment": segment,
            "latitude": best["latitude"], "longitude": best["longitude"], "hazard": hazard,
            "severity": best["severity"], "exposure": best["exposure"], "environment": best["environment"],
            "trend": trend, "risk": risk, "confidence": best["detail"]["mean_confidence"],
            "source": "image_pipeline", "evidence": {
                "images": [p["image_path"].name for p in items], "selected_image": best["image_path"].name,
                "model_count": best["detail"]["count"], "boxes_xyxy": best["boxes"],
                "area_fraction": best["detail"]["area_fraction"], "confidence_threshold": args.conf,
            },
            "advisory": driver_advisory(risk),
            "notification_status": "simulated_outbox" if risk >= 40 else "not_queued_low_risk",
        }
        store.add(event)
        run_events.append(event)
        thumbs[event_id] = best["thumb"]
        for item in items:
            d = item["detail"]
            log_rows.append({
                "timestamp": event["timestamp"], "run_id": run_id, "event_id": event_id,
                "image": item["image_path"].name, "segment": segment, "hazard": hazard,
                "detections": d["count"], "box_area_pct": round(d["area_fraction"] * 100, 2),
                "mean_confidence": d["mean_confidence"], "severity": item["severity"],
                "exposure": item["exposure"], "environment": item["environment"],
                "trend": trend, "risk": risk,
            })

    append_detection_log(Path(args.log), log_rows)
    export_events(store, Path(args.events_csv))
    make_map(run_events, thumbs, Path(args.out))
    print(f"Model: {weights} | confidence threshold: {args.conf:.2f}")
    print(f"{'Segment':38s} {'count':>5s} {'severity':>8s} {'risk':>8s}")
    print("-" * 64)
    for event in sorted(run_events, key=lambda e: e["risk"], reverse=True):
        count = event["evidence"]["model_count"]
        print(f"{event['segment'][:38]:38s} {count:5d} {event['severity']:8.2f} {event['risk']:7.1f}%")
    print(f"Map: {args.out}\nAnnotated images: {annotated_dir}\nEvent history: {args.db}\nCSV log: {args.log}")
    print("Driver actions and notifications are simulated only.")


def watch_video(args) -> None:
    """Annotate a video file or webcam stream; optionally save throttled demo events."""
    try:
        import cv2
    except ImportError as exc:
        raise RuntimeError("Video input needs OpenCV. Run: python -m pip install opencv-python") from exc
    try:
        from ultralytics import YOLO
    except ImportError as exc:
        raise RuntimeError("YOLO needs Ultralytics. Run: python -m pip install ultralytics") from exc
    if not 0 < args.conf <= 1:
        raise ValueError("--conf must be greater than 0 and at most 1")
    if args.stride < 1:
        raise ValueError("--stride must be at least 1")
    if args.event_cooldown < 1:
        raise ValueError("--event-cooldown must be at least 1 second")
    if args.record_events and (args.latitude is None or args.longitude is None):
        raise ValueError("--record-events requires --latitude and --longitude")
    if args.record_events:
        if not -90 <= args.latitude <= 90 or not -180 <= args.longitude <= 180:
            raise ValueError("Recorded event coordinates must be valid latitude/longitude")
        unit(args.exposure, "exposure")
        unit(args.environment, "environment")
    weights = Path(args.weights)
    if not weights.exists():
        raise FileNotFoundError(f"Model weights not found: {weights}")

    source = int(args.source) if args.source.lstrip("-").isdigit() else args.source
    if isinstance(source, str) and not Path(source).exists():
        raise FileNotFoundError(f"Video file not found: {source}")
    capture = cv2.VideoCapture(source)
    if not capture.isOpened():
        capture.release()
        raise RuntimeError(f"Could not open video/camera source: {args.source}")
    ok, frame = capture.read()
    if not ok or frame is None:
        capture.release()
        raise RuntimeError(f"No frames were read from source: {args.source}")

    height, width = frame.shape[:2]
    fps = float(capture.get(cv2.CAP_PROP_FPS))
    if fps <= 0 or fps > 240:
        fps = 20.0
    output = Path(args.out)
    output.parent.mkdir(parents=True, exist_ok=True)
    writer = cv2.VideoWriter(
        str(output), cv2.VideoWriter_fourcc(*"mp4v"), fps, (width, height)
    )
    if not writer.isOpened():
        capture.release()
        raise RuntimeError(f"Could not create annotated video: {output}")

    model = YOLO(str(weights))
    store = EventStore(args.db) if args.record_events else None
    last_event_at = -float(args.event_cooldown)
    frame_index = 0
    sampled_frames = 0
    detection_frames = 0
    saved_events = 0
    run_id = str(uuid.uuid4())
    log_path = Path(args.log)
    log_path.parent.mkdir(parents=True, exist_ok=True)
    new_log = not log_path.exists() or log_path.stat().st_size == 0
    log_fields = ["timestamp", "run_id", "source", "frame", "video_time_s", "detections", "mean_confidence", "severity", "event_id"]

    try:
        with log_path.open("a", newline="", encoding="utf-8") as log_file:
            log_writer = csv.DictWriter(log_file, fieldnames=log_fields)
            if new_log:
                log_writer.writeheader()

            while ok and frame is not None:
                rendered = frame
                if frame_index % args.stride == 0:
                    result = model.predict(source=frame, conf=args.conf, verbose=False)[0]
                    boxes = result.boxes.xyxy.cpu().numpy().tolist()
                    confidences = result.boxes.conf.cpu().numpy().tolist()
                    severity, detail = severity_from_boxes(boxes, confidences, width, height)
                    rendered = result.plot()
                    cv2.rectangle(rendered, (0, max(0, height - 34)), (width, height), (39, 45, 41), -1)
                    cv2.putText(
                        rendered,
                        f"RoadSense | potholes: {detail['count']} | conf: {args.conf:.2f}",
                        (10, max(20, height - 11)),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.55, (248, 246, 239), 1, cv2.LINE_AA,
                    )
                    sampled_frames += 1
                    if detail["count"]:
                        detection_frames += 1

                    event_id = ""
                    now = time.monotonic()
                    if (
                        store is not None
                        and detail["count"] > 0
                        and now - last_event_at >= args.event_cooldown
                    ):
                        previous = store.latest_severity(args.segment, "pothole")
                        trend = trend_score(severity, previous)
                        risk = compute_risk(severity, args.exposure, args.environment, trend)
                        event = {
                            "event_id": str(uuid.uuid4()), "timestamp": utc_now(),
                            "segment": args.segment, "latitude": args.latitude, "longitude": args.longitude,
                            "hazard": "pothole", "severity": severity, "exposure": args.exposure,
                            "environment": args.environment, "trend": trend, "risk": risk,
                            "confidence": detail["mean_confidence"], "source": "video_pipeline",
                            "evidence": {
                                "source": str(args.source), "frame": frame_index,
                                "video_time_seconds": round(frame_index / fps, 2),
                                "model_count": detail["count"], "confidence_threshold": args.conf,
                                "boxes_xyxy": boxes,
                            },
                            "advisory": driver_advisory(risk),
                            "notification_status": "simulated_outbox" if risk >= 40 else "not_queued_low_risk",
                        }
                        if store.add(event):
                            event_id = event["event_id"]
                            saved_events += 1
                        last_event_at = now

                    log_writer.writerow({
                        "timestamp": utc_now(), "run_id": run_id, "source": args.source,
                        "frame": frame_index, "video_time_s": round(frame_index / fps, 2),
                        "detections": detail["count"], "mean_confidence": detail["mean_confidence"],
                        "severity": severity, "event_id": event_id,
                    })

                writer.write(rendered)
                if args.display:
                    cv2.imshow("RoadSense · supervised demo (Q to stop)", rendered)
                    if cv2.waitKey(1) & 0xFF in (ord("q"), 27):
                        break
                frame_index += 1
                ok, frame = capture.read()
    finally:
        capture.release()
        writer.release()
        if args.display:
            cv2.destroyAllWindows()

    print(f"Processed {frame_index} frames; inferred on {sampled_frames}; detection frames: {detection_frames}.")
    print(f"Annotated video: {output.resolve()}")
    print(f"Frame log: {log_path.resolve()}")
    if store is not None:
        print(f"Events saved: {saved_events} (cooldown: {args.event_cooldown}s; map positions use supplied fixed coordinates)")
        latest = {}
        for event in store.list_events(1000):
            latest.setdefault((event["segment"], event["hazard"]), event)
        if latest:
            make_map(list(latest.values()), {}, Path(args.map_out))
            print(f"Event map: {Path(args.map_out).resolve()}")
    print("All advisories and notifications are simulations; this command never controls a vehicle.")


def event_from_request(payload: dict, store: EventStore) -> dict:
    required = {"segment", "latitude", "longitude", "hazard", "severity", "exposure", "environment"}
    missing = required - set(payload)
    if missing:
        raise ValueError(f"Missing fields: {', '.join(sorted(missing))}")
    hazard = str(payload["hazard"]).strip().lower().replace(" ", "_")
    if hazard not in HAZARDS:
        raise ValueError(f"Unsupported hazard. Use one of: {', '.join(sorted(HAZARDS))}")
    lat, lon = float(payload["latitude"]), float(payload["longitude"])
    if not -90 <= lat <= 90 or not -180 <= lon <= 180:
        raise ValueError("latitude/longitude are out of range")
    segment = str(payload["segment"]).strip()
    if not segment or len(segment) > 160:
        raise ValueError("segment must be 1–160 characters")
    severity = unit(payload["severity"], "severity")
    exposure = unit(payload["exposure"], "exposure")
    environment = unit(payload["environment"], "environment")
    previous = store.latest_severity(segment, hazard)
    trend = trend_score(severity, previous)
    risk = compute_risk(severity, exposure, environment, trend)
    confidence = None if payload.get("confidence") is None else unit(payload["confidence"], "confidence")
    return {
        "event_id": str(payload.get("event_id") or uuid.uuid4()), "timestamp": utc_now(),
        "segment": segment, "latitude": lat, "longitude": lon, "hazard": hazard,
        "severity": severity, "exposure": exposure, "environment": environment,
        "trend": trend, "risk": risk, "confidence": confidence,
        "source": str(payload.get("source") or "hardware_api")[:100],
        "evidence": payload.get("evidence", {}), "advisory": driver_advisory(risk),
        "notification_status": "simulated_outbox" if risk >= 40 else "not_queued_low_risk",
    }


def serve(args) -> None:
    token = os.environ.get("ROADSENSE_API_TOKEN", "")
    if args.host not in {"127.0.0.1", "localhost", "::1"} and len(token) < 24:
        raise ValueError("A non-local network bind requires ROADSENSE_API_TOKEN with at least 24 characters")
    store = EventStore(args.db)

    class Handler(BaseHTTPRequestHandler):
        server_version = "RoadSenseDemo/1.0"

        def reply(self, status: int, payload: dict) -> None:
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def reply_html_file(self, path: Path) -> None:
            body = path.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(body)

        def authorized(self) -> bool:
            if self.server.server_address[0] in {"127.0.0.1", "localhost", "::1"}:
                return True
            return self.headers.get("Authorization", "") == f"Bearer {token}"

        def do_GET(self):
            parsed = urlparse(self.path)
            if parsed.path in {"/", "/dashboard", "/dashboard.html"}:
                dashboard = Path(__file__).with_name("dashboard.html")
                if not dashboard.is_file():
                    return self.reply(503, {"error": "dashboard.html is missing"})
                return self.reply_html_file(dashboard)
            if parsed.path == "/health":
                return self.reply(200, {"ok": True, "mode": "demo", "external_notifications": False})
            if parsed.path == "/api/v1/map.html":
                if not self.authorized():
                    return self.reply(401, {"error": "unauthorized"})
                map_path = Path(args.map_out)
                if not map_path.is_file():
                    return self.reply(404, {"error": "no_event_map_yet"})
                return self.reply_html_file(map_path)
            if parsed.path == "/api/v1/map":
                if not self.authorized():
                    return self.reply(401, {"error": "unauthorized"})
                latest = {}
                for event in store.list_events(1000):
                    latest.setdefault((event["segment"], event["hazard"]), event)
                if not latest:
                    return self.reply(404, {"error": "no_events_yet"})
                map_path = Path(args.map_out)
                try:
                    make_map(list(latest.values()), {}, map_path)
                except (RuntimeError, ValueError) as exc:
                    return self.reply(500, {"error": str(exc)})
                return self.reply(200, {
                    "map_file": str(map_path.resolve()), "url": "/api/v1/map.html",
                    "segments": len(latest),
                })
            if parsed.path != "/api/v1/events":
                return self.reply(404, {"error": "not_found"})
            if not self.authorized():
                return self.reply(401, {"error": "unauthorized"})
            limit = parse_qs(parsed.query).get("limit", ["100"])[0]
            try:
                return self.reply(200, {"events": store.list_events(int(limit))})
            except ValueError:
                return self.reply(400, {"error": "limit must be an integer"})

        def do_POST(self):
            if urlparse(self.path).path != "/api/v1/events":
                return self.reply(404, {"error": "not_found"})
            if not self.authorized():
                return self.reply(401, {"error": "unauthorized"})
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if length <= 0 or length > 16384:
                    raise ValueError("request body must be 1–16384 bytes")
                payload = json.loads(self.rfile.read(length))
                if not isinstance(payload, dict):
                    raise ValueError("JSON body must be an object")
                event = event_from_request(payload, store)
                inserted = store.add(event)
                return self.reply(201 if inserted else 200, {
                    "event": event, "duplicate": not inserted,
                    "note": "Advisory and alert outbox are local simulation only; no vehicle command or external message was sent.",
                })
            except (ValueError, TypeError, json.JSONDecodeError) as exc:
                return self.reply(400, {"error": str(exc)})

        def log_message(self, fmt, *args):
            print(f"[RoadSense API] {self.address_string()} {fmt % args}")

    server = ThreadingHTTPServer((args.host, args.port), Handler)
    print(f"RoadSense event API listening on http://{args.host}:{args.port}")
    print("GET /dashboard | POST /api/v1/events | GET /api/v1/events | GET /api/v1/map | GET /health")
    if args.host not in {"127.0.0.1", "localhost", "::1"}:
        print("Network mode: bearer token required. Keep this on a trusted private network.")
    print("Notifications and driving actions are disabled; this API writes a local simulation outbox.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("Stopping RoadSense API...")
    finally:
        server.server_close()


def main() -> None:
    parser = argparse.ArgumentParser(description="RoadSense safe prototype")
    commands = parser.add_subparsers(dest="command", required=True)
    image_cmd = commands.add_parser("analyze", help="run pothole detection, score risk and build a map")
    image_cmd.add_argument("--images", default="sample_data/field_images")
    image_cmd.add_argument("--weights", default="best.pt")
    image_cmd.add_argument("--cameras", default="camera_locations.csv")
    image_cmd.add_argument("--conf", type=float, default=0.3)
    image_cmd.add_argument("--out", default="roadsense_live_map.html")
    image_cmd.add_argument("--annotated", default="annotated")
    image_cmd.add_argument("--db", default="roadsense_events.sqlite")
    image_cmd.add_argument("--log", default="detections_log.csv")
    image_cmd.add_argument("--events-csv", default="events.csv")
    image_cmd.set_defaults(func=analyze)
    video_cmd = commands.add_parser("watch", help="annotate a video or webcam stream with pothole detections")
    video_cmd.add_argument("--source", default="0", help="webcam index like 0, or a video file path")
    video_cmd.add_argument("--weights", default="best.pt")
    video_cmd.add_argument("--conf", type=float, default=0.3)
    video_cmd.add_argument("--stride", type=int, default=3, help="run inference on every Nth frame")
    video_cmd.add_argument("--out", default="roadsense_annotated.mp4")
    video_cmd.add_argument("--display", action="store_true", help="show a live preview; press Q or Esc to stop")
    video_cmd.add_argument("--record-events", action="store_true", help="store throttled simulated events in SQLite")
    video_cmd.add_argument("--segment", default="Supervised video demo")
    video_cmd.add_argument("--latitude", type=float)
    video_cmd.add_argument("--longitude", type=float)
    video_cmd.add_argument("--exposure", type=float, default=0.50)
    video_cmd.add_argument("--environment", type=float, default=0.50)
    video_cmd.add_argument("--event-cooldown", type=int, default=30)
    video_cmd.add_argument("--db", default="roadsense_events.sqlite")
    video_cmd.add_argument("--log", default="video_detections.csv")
    video_cmd.add_argument("--map-out", default="roadsense_video_map.html")
    video_cmd.set_defaults(func=watch_video)
    api_cmd = commands.add_parser("serve", help="start local hardware/sensor event API")
    api_cmd.add_argument("--host", default="127.0.0.1")
    api_cmd.add_argument("--port", type=int, default=8765)
    api_cmd.add_argument("--db", default="roadsense_events.sqlite")
    api_cmd.add_argument("--map-out", default="roadsense_events_map.html")
    api_cmd.set_defaults(func=serve)
    args = parser.parse_args()
    try:
        args.func(args)
    except (FileNotFoundError, ValueError, RuntimeError) as exc:
        print(f"RoadSense error: {exc}", file=sys.stderr)
        raise SystemExit(2)


if __name__ == "__main__":
    main()
