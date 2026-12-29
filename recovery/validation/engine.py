from datetime import datetime

from recovery.backup.engine import (
    build_manifest,
    compare_manifests,
)


def calculate_rpo(snapshot_time, incident_time):
    snapshot = datetime.fromisoformat(
        snapshot_time.replace("Z", "+00:00")
    )

    incident = datetime.fromisoformat(
        incident_time.replace("Z", "+00:00")
    )

    if snapshot.tzinfo is None or incident.tzinfo is None:
        raise ValueError("Timezone required")

    seconds = (incident - snapshot).total_seconds()

    if seconds < 0:
        raise ValueError("Snapshot is newer than incident")

    return seconds


def calculate_rto(incident_time, verified_time):
    incident = datetime.fromisoformat(
        incident_time.replace("Z", "+00:00")
    )

    verified = datetime.fromisoformat(
        verified_time.replace("Z", "+00:00")
    )

    if incident.tzinfo is None or verified.tzinfo is None:
        raise ValueError("Timezone required")

    seconds = (verified - incident).total_seconds()

    if seconds < 0:
        raise ValueError("Invalid recovery timestamps")

    return seconds


def verify_restoration(expected_manifest, restored_root):
    actual_manifest = build_manifest(restored_root)

    return compare_manifests(
        expected_manifest,
        actual_manifest,
    )
