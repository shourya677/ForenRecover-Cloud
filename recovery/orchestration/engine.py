import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from recovery.backup.engine import (
    ResticEngine,
    build_manifest,
)

from recovery.simulation.engine import (
    create_synthetic_source,
    simulate_incident,
)

from recovery.validation.engine import calculate_rpo


DRILL_SPECS = (
    {
        "drill_id": "DRILL-001",
        "case_title": "Synthetic Ransomware Incident",
        "scenario": "Synthetic ransomware impact",
        "file_count": 40,
    },
    {
        "drill_id": "DRILL-002",
        "case_title": "Unauthorized Access Investigation",
        "scenario": "Unauthorized access impact",
        "file_count": 30,
    },
    {
        "drill_id": "DRILL-003",
        "case_title": "Suspicious Data Access Investigation",
        "scenario": "Suspicious data access impact",
        "file_count": 30,
    },
)


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def write_json(path, data):
    path = Path(path)

    with path.open("x", encoding="utf-8") as handle:
        json.dump(
            data,
            handle,
            indent=2,
            ensure_ascii=False,
            allow_nan=False,
        )


class RecoveryOrchestrator:

    def __init__(
        self,
        database_path,
        workspace,
        restic_executable,
    ):
        self.database_path = Path(database_path).resolve()
        self.workspace = Path(workspace).resolve()
        self.restic_executable = Path(
            restic_executable
        ).resolve()

        if not self.database_path.is_file():
            raise FileNotFoundError("Database missing")

        if not self.restic_executable.is_file():
            raise FileNotFoundError("Restic missing")

    def resolve_cases(self):
        connection = sqlite3.connect(
            self.database_path.as_uri() + "?mode=ro",
            uri=True,
        )

        connection.row_factory = sqlite3.Row

        try:
            result = {}

            for spec in DRILL_SPECS:
                rows = connection.execute(
                    """
                    SELECT id, title, status
                    FROM cases
                    WHERE title = ?
                    """,
                    (spec["case_title"],),
                ).fetchall()

                if len(rows) != 1:
                    raise RuntimeError(
                        "Expected exactly one case: "
                        + spec["case_title"]
                    )

                case = dict(rows[0])

                if case["status"] == "CLOSED":
                    raise RuntimeError(
                        "Closed case rejected"
                    )

                result[spec["drill_id"]] = case

            if len({
                case["id"]
                for case in result.values()
            }) != 3:
                raise RuntimeError(
                    "Duplicate forensic case mapping"
                )

            return result

        finally:
            connection.close()

    def prepare_drill(self, spec, case):

        drill_id = spec["drill_id"]

        if drill_id not in {
            item["drill_id"]
            for item in DRILL_SPECS
        }:
            raise ValueError("Unknown drill")

        drill_root = self.workspace / drill_id

        drill_root.mkdir(
            parents=False,
            exist_ok=False,
        )

        source = drill_root / "source"
        repository = drill_root / "repository"
        incident_state = drill_root / "incident_state"
        password = drill_root / "password.secret"
        cache = drill_root / "cache"

        print(f"\n=== {drill_id} ===")
        print("Case:", case["title"])

        started_at = utc_now()

        manifest = create_synthetic_source(
            source,
            spec["file_count"],
            spec["scenario"],
        )

        if len(manifest) != spec["file_count"]:
            raise RuntimeError(
                "Synthetic file count mismatch"
            )

        print(
            "[PASS] Synthetic files:",
            len(manifest),
        )

        engine = ResticEngine(
            repository,
            password,
            cache,
            executable=self.restic_executable,
        )

        engine.initialize()

        backup = engine.backup(
            source,
            drill_id.lower(),
        )

        print(
            "[PASS] Snapshot:",
            backup["snapshot_id"],
        )

        check = engine.check()

        if check["valid"] is not True:
            raise RuntimeError(
                "Repository integrity failure"
            )

        print("[PASS] Repository integrity")

        incident_time = utc_now()

        simulation = simulate_incident(
            source,
            incident_state,
        )

        if simulation["impact_detected"] is not True:
            raise RuntimeError(
                "No simulated incident impact"
            )

        if build_manifest(source) != manifest:
            raise RuntimeError(
                "Original source changed"
            )

        unavailable = len(simulation["unavailable_files"])
        altered = len(simulation["altered_files"])
        unchanged = len(simulation["unchanged_files"])

        if (
            unavailable + altered + unchanged
            != len(manifest)
        ):
            raise RuntimeError(
                "Incident accounting mismatch"
            )

        recovery_point_age = calculate_rpo(
            backup["snapshot_time"],
            incident_time,
        )

        metadata = {
            "drill_id": drill_id,
            "case_id": case["id"],
            "case_title": case["title"],
            "scenario": spec["scenario"],
            "synthetic_only": True,
            "status": "PREPARED",
            "started_at": started_at,
            "incident_time": incident_time,
            "snapshot_id": backup["snapshot_id"],
            "snapshot_time": backup["snapshot_time"],
            "backup_seconds": backup["backup_seconds"],
            "repository_integrity": True,
            "repository_check_seconds": check[
                "duration_seconds"
            ],
            "expected_files": len(manifest),
            "recovery_point_age_seconds": (
                recovery_point_age
            ),
            "simulation": simulation,
            "manifest": manifest,
            "source_preserved": True,
        }

        write_json(
            drill_root / "manifest.json",
            metadata,
        )

        print("[PASS] Incident simulated")
        print("Unavailable:", unavailable)
        print("Altered:", altered)
        print("Unchanged:", unchanged)

        print(
            "Recovery point age:",
            round(recovery_point_age, 6),
            "seconds",
        )

        print("[PASS] Original source preserved")
        print("[PASS] Drill manifest generated")

        return metadata

    def prepare_all(self):

        if self.workspace.exists():
            raise RuntimeError(
                "Workspace already exists"
            )

        cases = self.resolve_cases()

        self.workspace.mkdir(
            parents=True,
            exist_ok=False,
        )

        results = []

        for spec in DRILL_SPECS:
            result = self.prepare_drill(
                spec,
                cases[spec["drill_id"]],
            )

            results.append(result)

        total_files = sum(
            item["expected_files"]
            for item in results
        )

        if len(results) != 3 or total_files != 100:
            raise RuntimeError(
                "Formal drill dataset mismatch"
            )

        summary = {
            "synthetic_only": True,
            "status": "PREPARED",
            "prepared_at": utc_now(),
            "total_drills": len(results),
            "total_files": total_files,
            "drills": results,
        }

        write_json(
            self.workspace / "preparation.json",
            summary,
        )

        return summary
