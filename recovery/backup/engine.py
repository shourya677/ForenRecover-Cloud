import hashlib
import json
import os
import secrets
import subprocess
import time
import uuid

from datetime import datetime, timezone
from pathlib import Path

from backend.app.core.config import RESTIC_EXECUTABLE


def utc_now():
    return datetime.now(timezone.utc)


def file_hash(path):
    digest = hashlib.sha256()

    with Path(path).open("rb") as handle:
        for chunk in iter(
            lambda: handle.read(1024 * 1024), b""
        ):
            digest.update(chunk)

    return digest.hexdigest()


def is_link(path):
    return (
        path.is_symlink()
        or getattr(path, "is_junction", lambda: False)()
    )


def build_manifest(root):
    root = Path(root)

    if is_link(root) or not root.is_dir():
        raise ValueError("Unsafe manifest root")

    manifest = {}

    for path in sorted(root.rglob("*")):
        if is_link(path):
            raise ValueError("Links are not permitted")

        if path.is_file():
            relative = path.relative_to(root).as_posix()

            manifest[relative] = {
                "sha256": file_hash(path),
                "size_bytes": path.stat().st_size,
            }

    return manifest


def compare_manifests(expected, actual):
    missing = sorted(set(expected) - set(actual))
    unexpected = sorted(set(actual) - set(expected))

    modified = sorted(
        name for name in set(expected) & set(actual)
        if expected[name] != actual[name]
    )

    verified = sum(
        1 for name in expected
        if actual.get(name) == expected[name]
    )

    return {
        "valid": not (missing or unexpected or modified),
        "files_expected": len(expected),
        "files_verified": verified,
        "missing": missing,
        "unexpected": unexpected,
        "modified": modified,
        "success_rate": (
            verified / len(expected) * 100
            if expected else 100.0
        ),
    }


class ResticEngine:
    def __init__(
        self,
        repository,
        password_file,
        cache_directory,
        executable=RESTIC_EXECUTABLE,
    ):
        self.repository = Path(repository).resolve()
        self.password_file = Path(password_file).resolve()
        self.cache_directory = Path(cache_directory).resolve()
        self.executable = Path(executable).resolve()

        if not self.executable.is_file():
            raise FileNotFoundError("Restic executable missing")

    def run(self, *args, cwd=None):
        if not self.password_file.is_file():
            raise FileNotFoundError("Repository password missing")

        env = {
            key: value
            for key, value in os.environ.items()
            if not key.upper().startswith("RESTIC_")
        }

        env["RESTIC_REPOSITORY"] = str(self.repository)
        env["RESTIC_PASSWORD_FILE"] = str(self.password_file)
        env["RESTIC_CACHE_DIR"] = str(self.cache_directory)

        result = subprocess.run(
            [str(self.executable), *map(str, args)],
            cwd=cwd,
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=300,
        )

        if result.returncode != 0:
            raise RuntimeError(
                f"Restic {args[0]} failed "
                f"(exit code {result.returncode}): "
                f"{result.stderr}"
            )

        return result.stdout

    def initialize(self):
        self.repository.parent.mkdir(
            parents=True, exist_ok=True
        )

        self.password_file.parent.mkdir(
            parents=True, exist_ok=True
        )

        if (self.repository / "config").is_file():
            if not self.password_file.is_file():
                raise RuntimeError(
                    "Existing repository password missing"
                )

            self.snapshots()
            return

        if self.repository.exists():
            if any(self.repository.iterdir()):
                raise RuntimeError(
                    "Repository directory is not empty"
                )

        if not self.password_file.exists():
            with self.password_file.open(
                "x", encoding="ascii"
            ) as handle:
                handle.write(secrets.token_urlsafe(48))

        self.run("init")

    def snapshots(self):
        return json.loads(
            self.run("snapshots", "--json")
        )

    def backup(self, source, tag):
        source = Path(source).resolve()

        if not source.is_dir():
            raise ValueError("Backup source missing")

        if not build_manifest(source):
            raise ValueError("Backup source is empty")

        started = time.perf_counter()

        output = self.run(
            "backup",
            ".",
            "--tag",
            tag,
            "--json",
            cwd=source,
        )

        duration = time.perf_counter() - started

        records = [
            json.loads(line)
            for line in output.splitlines()
            if line.strip()
        ]

        summary = next(
            record for record in records
            if record.get("message_type") == "summary"
        )

        snapshot_id = summary["snapshot_id"]

        matches = [
            item for item in self.snapshots()
            if item["id"].startswith(snapshot_id)
        ]

        if len(matches) != 1:
            raise RuntimeError("Snapshot identification failed")

        return {
            "snapshot_id": matches[0]["id"],
            "snapshot_time": matches[0]["time"],
            "backup_seconds": duration,
        }

    def check(self):
        started = time.perf_counter()

        self.run("check", "--read-data")

        return {
            "valid": True,
            "duration_seconds": time.perf_counter() - started,
        }

    def restore(self, snapshot_id, target):
        target = Path(target)

        if (
            len(snapshot_id) != 64
            or any(c not in "0123456789abcdef"
                   for c in snapshot_id)
        ):
            raise ValueError("Invalid snapshot identifier")

        if target.exists():
            if is_link(target) or any(target.iterdir()):
                raise ValueError(
                    "Restore target must be empty"
                )
        else:
            target.mkdir(parents=True)

        started = time.perf_counter()

        self.run(
            "restore",
            snapshot_id,
            "--target",
            str(target.resolve()),
            "--verify",
        )

        return {
            "restore_seconds": time.perf_counter() - started,
            "target": str(target.resolve()),
        }
