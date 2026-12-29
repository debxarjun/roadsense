"""Small SQLite event store and local simulated alert outbox."""

from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path


class EventStore:
    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.database() as db:
            db.execute(
                """CREATE TABLE IF NOT EXISTS events (
                    event_id TEXT PRIMARY KEY,
                    timestamp TEXT NOT NULL,
                    segment TEXT NOT NULL,
                    latitude REAL NOT NULL,
                    longitude REAL NOT NULL,
                    hazard TEXT NOT NULL,
                    severity REAL NOT NULL,
                    exposure REAL NOT NULL,
                    environment REAL NOT NULL,
                    trend REAL NOT NULL,
                    risk REAL NOT NULL,
                    confidence REAL,
                    source TEXT NOT NULL,
                    evidence_json TEXT NOT NULL,
                    advisory TEXT NOT NULL,
                    notification_status TEXT NOT NULL
                )"""
            )
            db.execute("CREATE INDEX IF NOT EXISTS events_segment_time ON events(segment, timestamp)")

    def connect(self):
        db = sqlite3.connect(self.path, timeout=15)
        db.row_factory = sqlite3.Row
        return db

    @contextmanager
    def database(self):
        db = self.connect()
        try:
            yield db
            db.commit()
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()

    def latest_severity(self, segment: str, hazard: str) -> float | None:
        with self.database() as db:
            row = db.execute(
                "SELECT severity FROM events WHERE segment=? AND hazard=? ORDER BY timestamp DESC, rowid DESC LIMIT 1",
                (segment, hazard),
            ).fetchone()
        return None if row is None else float(row["severity"])

    def add(self, event: dict) -> bool:
        """Insert one event; return False for an already-seen event_id."""
        try:
            with self.database() as db:
                db.execute(
                    """INSERT INTO events VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        event["event_id"], event["timestamp"], event["segment"], event["latitude"],
                        event["longitude"], event["hazard"], event["severity"], event["exposure"],
                        event["environment"], event["trend"], event["risk"], event.get("confidence"),
                        event["source"], json.dumps(event.get("evidence", {}), ensure_ascii=False),
                        event["advisory"], event["notification_status"],
                    ),
                )
        except sqlite3.IntegrityError:
            return False
        if event["risk"] >= 40:
            outbox = self.path.with_name("alerts_outbox.jsonl")
            with outbox.open("a", encoding="utf-8") as f:
                f.write(json.dumps(event, ensure_ascii=False) + "\n")
        return True

    def list_events(self, limit: int = 100) -> list[dict]:
        limit = max(1, min(int(limit), 1000))
        with self.database() as db:
            rows = db.execute(
                "SELECT * FROM events ORDER BY timestamp DESC, rowid DESC LIMIT ?", (limit,)
            ).fetchall()
        return [self.row_dict(row) for row in rows]

    def all_events(self) -> list[dict]:
        with self.database() as db:
            rows = db.execute("SELECT * FROM events ORDER BY timestamp, rowid").fetchall()
        return [self.row_dict(row) for row in rows]

    @staticmethod
    def row_dict(row: sqlite3.Row) -> dict:
        result = dict(row)
        result["evidence"] = json.loads(result.pop("evidence_json"))
        return result


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")

