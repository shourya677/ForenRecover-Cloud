import csv
import hashlib
import io
import json

from datetime import datetime, timezone

from backend.app.services.forensic_service import (
    canonical_json,
    required_text,
)


ALLOWED_SEVERITIES = {
    "INFO", "LOW", "MEDIUM", "HIGH", "CRITICAL"
}

MAX_EVENTS_PER_FILE = 10000


def normalize_timestamp(value):
    if not isinstance(value, str):
        raise ValueError("Timestamp must be text")

    timestamp = datetime.fromisoformat(
        value.replace("Z", "+00:00")
    )

    if timestamp.tzinfo is None:
        raise ValueError("Timestamp must include timezone")

    return timestamp.astimezone(
        timezone.utc
    ).isoformat(timespec="microseconds")


def parse_events(filename, content):
    text = content.decode("utf-8-sig")
    filename = filename.lower()

    if filename.endswith(".json"):
        data = json.loads(text)

        if isinstance(data, dict):
            data = data.get("events", [data])

        if not isinstance(data, list):
            raise ValueError("Expected JSON event list")

    elif filename.endswith(".csv"):
        data = list(csv.DictReader(io.StringIO(text)))

    elif filename.endswith(".jsonl"):
        data = [
            json.loads(line)
            for line in text.splitlines()
            if line.strip()
        ]

    else:
        raise ValueError("Unsupported timeline format")

    if len(data) > MAX_EVENTS_PER_FILE:
        raise ValueError("Event limit exceeded")

    events = []

    for item in data:
        if not isinstance(item, dict):
            raise ValueError("Invalid event object")

        severity = required_text(
            item.get("severity", "INFO"),
            "severity"
        ).upper()

        if severity not in ALLOWED_SEVERITIES:
            raise ValueError("Invalid severity")

        events.append({
            "event_time": normalize_timestamp(
                item.get("timestamp")
            ),
            "event_type": required_text(
                item.get("event_type"), "event_type"
            ),
            "source": required_text(
                item.get("source"), "source"
            ),
            "description": required_text(
                item.get("description"),
                "description",
                maximum=2000,
            ),
            "severity": severity,
        })

    return events


class TimelineEngine:
    def __init__(self, forensic_service):
        self.service = forensic_service
        self.database = forensic_service.database

    def ingest(self, evidence_id, actor="Timeline Engine"):
        evidence = self.service.get_evidence(evidence_id)

        integrity = self.service.verify_evidence(
            evidence_id, actor
        )

        if not integrity["valid"]:
            raise ValueError("Evidence integrity check failed")

        path = self.service.vault / evidence["stored_name"]

        content = path.read_bytes()

        if hashlib.sha256(content).hexdigest() != evidence["sha256"]:
            raise ValueError("Evidence changed during ingestion")

        events = parse_events(
            evidence["original_name"], content
        )

        inserted = 0

        with self.database.transaction() as connection:
            for index, event in enumerate(events):
                identity = canonical_json({
                    "evidence_id": evidence_id,
                    "index": index,
                    "event": event,
                })

                event_id = "EVT-" + hashlib.sha256(
                    identity.encode("utf-8")
                ).hexdigest()

                cursor = connection.execute(
                    """
                    INSERT INTO timeline_events (
                        id, case_id, evidence_id,
                        event_time, event_type,
                        source, description, severity
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(id) DO NOTHING
                    """,
                    (
                        event_id,
                        evidence["case_id"],
                        evidence_id,
                        event["event_time"],
                        event["event_type"],
                        event["source"],
                        event["description"],
                        event["severity"],
                    ),
                )

                inserted += cursor.rowcount

            self.service._append_custody(
                connection,
                evidence_id,
                "TIMELINE_EXTRACTED",
                actor,
                {
                    "events_parsed": len(events),
                    "events_inserted": inserted,
                },
            )

        return {
            "evidence_id": evidence_id,
            "parsed": len(events),
            "inserted": inserted,
            "duplicates": len(events) - inserted,
        }

    def get_timeline(self, case_id):
        self.service.get_case(case_id)

        with self.database.read() as connection:
            rows = connection.execute(
                """
                SELECT * FROM timeline_events
                WHERE case_id = ?
                ORDER BY event_time, id
                """,
                (case_id,),
            ).fetchall()

        return [dict(row) for row in rows]

    def correlate(self, case_id, window_seconds=300):
        if (
            not isinstance(window_seconds, int)
            or not 1 <= window_seconds <= 86400
        ):
            raise ValueError("Invalid correlation window")

        events = self.get_timeline(case_id)

        grouped = {}

        for event in events:
            grouped.setdefault(
                event["source"], []
            ).append(event)

        correlations = []

        for source, items in grouped.items():
            for first, second in zip(items, items[1:]):
                start = datetime.fromisoformat(
                    first["event_time"]
                )

                end = datetime.fromisoformat(
                    second["event_time"]
                )

                difference = (end - start).total_seconds()

                if difference > window_seconds:
                    continue

                if first["event_type"] == second["event_type"]:
                    continue

                correlations.append({
                    "source": source,
                    "first_event_id": first["id"],
                    "second_event_id": second["id"],
                    "first_event_type": first["event_type"],
                    "second_event_type": second["event_type"],
                    "difference_seconds": difference,
                    "classification": "TEMPORAL_ASSOCIATION",
                })

        return correlations
