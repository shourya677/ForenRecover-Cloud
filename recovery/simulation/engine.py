import json

from pathlib import Path

from recovery.backup.engine import (
    build_manifest,
    compare_manifests,
)


def create_synthetic_source(root, count, scenario):
    root = Path(root)

    if type(count) is not int or not 1 <= count <= 1000:
        raise ValueError("Invalid synthetic file count")

    if root.exists():
        raise ValueError("Source directory already exists")

    root.mkdir(parents=True)

    for index in range(1, count + 1):
        path = root / f"business_record_{index:03d}.json"

        record = {
            "synthetic": True,
            "record_id": index,
            "scenario": scenario,
            "department": "LAB-DEPARTMENT",
            "description": (
                "Fictional business record for recovery testing"
            ),
            "value": index * 100,
        }

        with path.open("x", encoding="utf-8") as handle:
            json.dump(record, handle, indent=2)

    return build_manifest(root)


def simulate_incident(source, incident_state):
    source = Path(source).resolve()
    incident_state = Path(incident_state).resolve()

    if (
        source == incident_state
        or source in incident_state.parents
        or incident_state in source.parents
    ):
        raise ValueError("Incident workspace overlaps source")

    if incident_state.exists():
        raise ValueError("Incident directory already exists")

    original = build_manifest(source)

    if not original:
        raise ValueError("Synthetic source is empty")

    incident_state.mkdir(parents=True)

    unavailable = []
    altered = []
    unchanged = []

    for index, relative in enumerate(sorted(original)):
        destination = incident_state / relative

        if index % 3 == 0:
            unavailable.append(relative)
            continue

        destination.parent.mkdir(
            parents=True, exist_ok=True
        )

        if index % 3 == 1:
            content = json.dumps({
                "synthetic": True,
                "state": "SIMULATED_INTEGRITY_FAILURE",
                "record": relative,
            }).encode("utf-8")

            altered.append(relative)

        else:
            content = (source / relative).read_bytes()
            unchanged.append(relative)

        with destination.open("xb") as handle:
            handle.write(content)

    actual = build_manifest(incident_state)

    comparison = compare_manifests(original, actual)

    if build_manifest(source) != original:
        raise RuntimeError("Original source changed")

    return {
        "simulation_type": "NON_DESTRUCTIVE",
        "original_files": len(original),
        "unavailable_files": unavailable,
        "altered_files": altered,
        "unchanged_files": unchanged,
        "impact_detected": not comparison["valid"],
        "comparison": comparison,
    }
