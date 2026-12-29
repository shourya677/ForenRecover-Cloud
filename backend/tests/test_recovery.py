import pytest

from recovery.backup.engine import (
    ResticEngine,
    build_manifest,
    compare_manifests,
)
from recovery.simulation.engine import (
    create_synthetic_source,
    simulate_incident,
)
from recovery.validation.engine import (
    calculate_rpo,
    calculate_rto,
    verify_restoration,
)


def test_synthetic_source(tmp_path):
    manifest = create_synthetic_source(
        tmp_path / "source", 10, "TEST"
    )

    assert len(manifest) == 10


def test_invalid_file_count(tmp_path):
    with pytest.raises(ValueError):
        create_synthetic_source(
            tmp_path / "source", 0, "TEST"
        )


def test_source_overwrite_blocked(tmp_path):
    source = tmp_path / "source"

    create_synthetic_source(source, 3, "TEST")

    with pytest.raises(ValueError):
        create_synthetic_source(source, 3, "TEST")


def test_matching_manifests(tmp_path):
    manifest = create_synthetic_source(
        tmp_path / "source", 5, "TEST"
    )

    result = compare_manifests(manifest, manifest)

    assert result["valid"]
    assert result["files_verified"] == 5
    assert result["success_rate"] == 100


def test_missing_file_detected():
    result = compare_manifests(
        {"file.txt": {"sha256": "abc"}},
        {},
    )

    assert not result["valid"]
    assert result["missing"] == ["file.txt"]


def test_modified_file_detected():
    result = compare_manifests(
        {"file.txt": {"sha256": "abc"}},
        {"file.txt": {"sha256": "xyz"}},
    )

    assert not result["valid"]
    assert result["modified"] == ["file.txt"]


def test_unexpected_file_detected():
    result = compare_manifests(
        {},
        {"extra.txt": {"sha256": "abc"}},
    )

    assert not result["valid"]
    assert result["unexpected"] == ["extra.txt"]


def test_simulation_preserves_source(tmp_path):
    source = tmp_path / "source"

    before = create_synthetic_source(
        source, 9, "TEST"
    )

    result = simulate_incident(
        source, tmp_path / "incident"
    )

    assert result["impact_detected"]
    assert len(result["unavailable_files"]) == 3
    assert len(result["altered_files"]) == 3
    assert len(result["unchanged_files"]) == 3

    assert build_manifest(source) == before


def test_simulation_overlap_rejected(tmp_path):
    source = tmp_path / "source"

    create_synthetic_source(source, 3, "TEST")

    with pytest.raises(ValueError):
        simulate_incident(source, source)


def test_simulation_existing_target_rejected(tmp_path):
    source = tmp_path / "source"
    incident = tmp_path / "incident"

    create_synthetic_source(source, 3, "TEST")

    incident.mkdir()

    with pytest.raises(ValueError):
        simulate_incident(source, incident)


def test_rpo_calculation():
    assert calculate_rpo(
        "2026-12-28T10:00:00+00:00",
        "2026-12-28T10:05:00+00:00",
    ) == 300


def test_rto_calculation():
    assert calculate_rto(
        "2026-12-28T10:05:00+00:00",
        "2026-12-28T10:07:00+00:00",
    ) == 120


def test_negative_rpo_rejected():
    with pytest.raises(ValueError):
        calculate_rpo(
            "2026-12-28T10:05:00+00:00",
            "2026-12-28T10:00:00+00:00",
        )


def test_negative_rto_rejected():
    with pytest.raises(ValueError):
        calculate_rto(
            "2026-12-28T10:05:00+00:00",
            "2026-12-28T10:00:00+00:00",
        )


def test_naive_timestamp_rejected():
    with pytest.raises(ValueError):
        calculate_rpo(
            "2026-12-28T10:00:00",
            "2026-12-28T10:05:00",
        )


def test_restore_nonempty_target_rejected(tmp_path):
    engine = ResticEngine(
        tmp_path / "repo",
        tmp_path / "password.secret",
        tmp_path / "cache",
    )

    target = tmp_path / "restore"
    target.mkdir()
    (target / "existing.txt").write_text("preserve")

    with pytest.raises(ValueError):
        engine.restore("a" * 64, target)

    assert (
        target / "existing.txt"
    ).read_text() == "preserve"


def test_real_restic_recovery(tmp_path):
    source = tmp_path / "source"

    manifest = create_synthetic_source(
        source, 5, "INTEGRATION_TEST"
    )

    engine = ResticEngine(
        tmp_path / "repository",
        tmp_path / "password.secret",
        tmp_path / "cache",
    )

    engine.initialize()

    backup = engine.backup(
        source, "integration-test"
    )

    assert len(backup["snapshot_id"]) == 64
    assert engine.check()["valid"]

    impact = simulate_incident(
        source, tmp_path / "incident"
    )

    assert impact["impact_detected"]

    restored = tmp_path / "restored"

    engine.restore(
        backup["snapshot_id"],
        restored,
    )

    result = verify_restoration(
        manifest, restored
    )

    assert result["valid"], result
    assert result["files_verified"] == 5
    assert result["success_rate"] == 100
    assert build_manifest(source) == manifest
