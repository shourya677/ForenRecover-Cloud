import hashlib
import json
import os
import shutil
import subprocess
import tempfile
import time

from datetime import datetime, timezone
from pathlib import Path


DRILL_IDS = (
    "DRILL-001",
    "DRILL-002",
    "DRILL-003",
)


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def run(*args, env=None):
    result = subprocess.run(
        list(args),
        env=env,
        capture_output=True,
        text=True,
        timeout=300,
    )

    if result.returncode != 0:
        raise RuntimeError(
            f"Command failed: {args[0]}\n"
            + result.stderr
        )

    return result.stdout


def verify_isolation():
    interfaces = {
        item.name
        for item in Path("/sys/class/net").iterdir()
    }

    if interfaces != {"lo"}:
        raise RuntimeError(
            "Unexpected network interfaces"
        )

    for version in ("-4", "-6"):
        routes = run(
            "ip",
            version,
            "route",
            "show",
            "table",
            "all",
        )

        for line in routes.splitlines():
            tokens = line.split()

            if "dev" in tokens:
                index = tokens.index("dev")

                if tokens[index + 1] != "lo":
                    raise RuntimeError(
                        "Non-loopback route detected"
                    )

            if tokens and tokens[0] == "default":
                raise RuntimeError(
                    "Default route detected"
                )

    print("[PASS] Guest network isolation")


def hash_file(path):
    digest = hashlib.sha256()

    with path.open("rb") as handle:
        for chunk in iter(
            lambda: handle.read(1024 * 1024),
            b"",
        ):
            digest.update(chunk)

    return digest.hexdigest()


def build_manifest(root):
    result = {}

    for path in sorted(root.rglob("*")):
        if path.is_symlink():
            raise RuntimeError(
                "Unexpected symbolic link"
            )

        if path.is_file():
            result[
                path.relative_to(root).as_posix()
            ] = {
                "sha256": hash_file(path),
                "size_bytes": path.stat().st_size,
            }

    return result


def recover_drill(media, workspace, drill_id):

    print(f"\n=== {drill_id} ===")

    package = media / drill_id

    metadata = json.loads(
        (package / "manifest.json").read_text(
            encoding="utf-8"
        )
    )

    if metadata["drill_id"] != drill_id:
        raise RuntimeError("Drill ID mismatch")

    if metadata["synthetic_only"] is not True:
        raise RuntimeError(
            "Non-synthetic package rejected"
        )

    expected = metadata["manifest"]

    if len(expected) != metadata["expected_files"]:
        raise RuntimeError("Manifest count mismatch")

    snapshot = metadata["snapshot_id"]

    if (
        len(snapshot) != 64
        or any(
            char not in "0123456789abcdef"
            for char in snapshot
        )
    ):
        raise RuntimeError("Invalid snapshot ID")

    verify_isolation()

    recovery_started_at = utc_now()
    overall_start = time.perf_counter()

    target = workspace / drill_id
    target.mkdir(mode=0o700)

    repository = target / "repository"
    restored = target / "restored"
    password = target / "password.secret"
    cache = target / "cache"

    try:
        shutil.copytree(
            package / "repository",
            repository,
        )

        run(
            "chmod",
            "-R",
            "u+rwX",
            str(repository),
        )

        shutil.copyfile(
            package / "password.secret",
            password,
        )

        password.chmod(0o600)

        restored.mkdir(mode=0o700)
        cache.mkdir(mode=0o700)

        env = {
            key: value
            for key, value in os.environ.items()
            if not key.startswith("RESTIC_")
        }

        env.update({
            "RESTIC_REPOSITORY": str(repository),
            "RESTIC_PASSWORD_FILE": str(password),
            "RESTIC_CACHE_DIR": str(cache),
        })

        print("[PASS] Writable repository copy")

        check_start = time.perf_counter()

        run(
            "restic",
            "check",
            "--read-data",
            env=env,
        )

        check_seconds = (
            time.perf_counter() - check_start
        )

        print("[PASS] Repository integrity")

        restore_start = time.perf_counter()

        run(
            "restic",
            "restore",
            snapshot,
            "--target",
            str(restored),
            "--verify",
            env=env,
        )

        actual = build_manifest(restored)

        missing = sorted(
            set(expected) - set(actual)
        )

        unexpected = sorted(
            set(actual) - set(expected)
        )

        modified = sorted(
            name
            for name in expected.keys()
            & actual.keys()
            if expected[name] != actual[name]
        )

        verified = sum(
            actual.get(name) == value
            for name, value in expected.items()
        )

        restore_seconds = (
            time.perf_counter() - restore_start
        )

        valid = (
            not missing
            and not unexpected
            and not modified
            and verified == len(expected)
        )

        if not valid:
            raise RuntimeError(
                "Restoration manifest mismatch"
            )

        verify_isolation()

        completed_at = utc_now()

        overall_seconds = (
            time.perf_counter() - overall_start
        )

        result = {
            "drill_id": drill_id,
            "case_id": metadata["case_id"],
            "snapshot_id": snapshot,
            "status": "VERIFIED",
            "synthetic_only": True,
            "network_isolated": True,
            "repository_integrity": True,
            "files_expected": len(expected),
            "files_verified": verified,
            "missing": missing,
            "unexpected": unexpected,
            "modified": modified,
            "success_rate": (
                verified / len(expected) * 100
            ),
            "recovery_started_at": (
                recovery_started_at
            ),
            "completed_at": completed_at,
            "repository_check_seconds": (
                check_seconds
            ),
            "restore_and_verify_seconds": (
                restore_seconds
            ),
            "guest_recovery_seconds": (
                overall_seconds
            ),
            "restored_manifest": actual,
        }

        print(
            "[PASS] Files verified:",
            f"{verified}/{len(expected)}",
        )

        print("Missing:", len(missing))
        print("Unexpected:", len(unexpected))
        print("Modified:", len(modified))

        print(
            "Restore and verify seconds:",
            round(restore_seconds, 6),
        )

        print(
            "Guest recovery seconds:",
            round(overall_seconds, 6),
        )

        return result

    finally:
        password.unlink(missing_ok=True)


def main():

    if os.geteuid() == 0:
        raise RuntimeError(
            "Do not execute recovery as root"
        )

    media = Path(__file__).resolve().parent

    mount_options = run(
        "findmnt",
        "-n",
        "-o",
        "OPTIONS",
        "--target",
        str(media),
    ).strip().split(",")

    if "ro" not in mount_options:
        raise RuntimeError(
            "Recovery media must be read-only"
        )

    print("========================================")
    print(" FORENRECOVER FORMAL RECOVERY")
    print("========================================")

    print("[PASS] Read-only recovery media")

    verify_isolation()

    print(run("restic", "version").strip())

    workspace = Path(
        tempfile.mkdtemp(
            prefix="forenrecover-formal-",
            dir=str(Path.home()),
        )
    )

    results = []

    for drill_id in DRILL_IDS:

        result = recover_drill(
            media,
            workspace,
            drill_id,
        )

        results.append(result)

        report = workspace / (
            drill_id + "-result.json"
        )

        with report.open(
            "x",
            encoding="utf-8",
        ) as handle:
            json.dump(result, handle, indent=2)

    expected = sum(
        item["files_expected"]
        for item in results
    )

    verified = sum(
        item["files_verified"]
        for item in results
    )

    if expected != 100 or verified != 100:
        raise RuntimeError(
            "Aggregate verification failed"
        )

    summary = {
        "status": "VERIFIED",
        "synthetic_only": True,
        "total_drills": len(results),
        "files_expected": expected,
        "files_verified": verified,
        "success_rate": verified / expected * 100,
        "completed_at": utc_now(),
        "drills": results,
    }

    report = workspace / "recovery-results.json"

    with report.open(
        "x",
        encoding="utf-8",
    ) as handle:
        json.dump(summary, handle, indent=2)

    print("\n=== AGGREGATE RECOVERY RESULTS ===")
    print("Drills verified:", len(results))
    print("Files expected:", expected)
    print("Files verified:", verified)
    print("Recovery success rate: 100%")
    print("Results:", report)
    print("Workspace:", workspace)

    print("========================================")
    print(" FORMAL RECOVERY COMPLETE")
    print("========================================")


if __name__ == "__main__":
    main()
