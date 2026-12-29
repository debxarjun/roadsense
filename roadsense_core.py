"""Shared scoring and validation logic for the RoadSense prototype."""

from __future__ import annotations

from typing import Iterable, Sequence

WEIGHTS = {"severity": 0.35, "exposure": 0.25, "environment": 0.20, "trend": 0.20}
HAZARDS = {
    "pothole", "waterlogging", "fallen_tree", "accident", "debris",
    "damaged_streetlight", "pedestrian_congestion", "wrong_way_driving",
}


def unit(value: float, name: str) -> float:
    value = float(value)
    if not 0.0 <= value <= 1.0:
        raise ValueError(f"{name} must be between 0 and 1")
    return value


def compute_risk(severity: float, exposure: float, environment: float, trend: float) -> float:
    values = {
        "severity": unit(severity, "severity"),
        "exposure": unit(exposure, "exposure"),
        "environment": unit(environment, "environment"),
        "trend": unit(trend, "trend"),
    }
    return round(100 * sum(WEIGHTS[key] * values[key] for key in WEIGHTS), 1)


def severity_from_boxes(
    boxes: Iterable[Sequence[float]], confidences: Iterable[float], width: int, height: int
) -> tuple[float, dict]:
    """Estimate 0–1 severity from 2D detections; this is a project heuristic."""
    boxes = list(boxes)
    confidences = [unit(c, "confidence") for c in confidences]
    if len(boxes) != len(confidences):
        raise ValueError("Each box must have one confidence value")
    if width <= 0 or height <= 0:
        raise ValueError("Image width and height must be positive")
    if not boxes:
        return 0.0, {"count": 0, "area_fraction": 0.0, "mean_confidence": 0.0}

    area = 0.0
    for box in boxes:
        x1, y1, x2, y2 = map(float, box)
        area += max(0.0, x2 - x1) * max(0.0, y2 - y1)
    area_fraction = min(1.0, area / (width * height))
    size_score = min(1.0, area_fraction / 0.15)
    count_score = min(1.0, len(boxes) / 5.0)
    mean_confidence = sum(confidences) / len(confidences)
    severity = 0.5 * size_score + 0.3 * count_score + 0.2 * mean_confidence
    return round(severity, 3), {
        "count": len(boxes),
        "area_fraction": round(area_fraction, 6),
        "mean_confidence": round(mean_confidence, 3),
    }


def trend_score(current: float, previous: float | None) -> float:
    current = unit(current, "current severity")
    if previous is None:
        return 0.5
    previous = unit(previous, "previous severity")
    return round(max(0.0, min(1.0, 0.5 + current - previous)), 3)


def risk_band(risk: float) -> str:
    if risk >= 70:
        return "high"
    if risk >= 40:
        return "moderate"
    return "low"


def driver_advisory(risk: float) -> str:
    """Text-only recommendation for the demo; it never commands vehicle hardware."""
    if risk >= 70:
        return "High risk: alert the driver to slow down and stop safely if needed."
    if risk >= 40:
        return "Moderate risk: alert the driver to reduce speed and keep clear."
    return "Low risk: continue monitoring and follow normal driving practice."

