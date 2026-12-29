import hashlib
import hmac
import json
import uuid

from datetime import datetime, timezone
from pathlib import Path

from backend.app.core.config import (
    EVIDENCE_VAULT,
    MAX_EVIDENCE_SIZE,
)
from backend.app.core.database import Database


GENESIS_HASH = "0" * 64


def utc_now():
    return datetime.now(timezone.utc).isoformat(
        timespec="microseconds"
    )


def new_id(prefix):
    return f"{prefix}-{uuid.uuid4().hex}"


def required_text(value, field, maximum=255):
    if not isinstance(value, str):
        raise ValueError(f"{field} must be text")

    value = value.strip()

    if not value or len(value) > maximum:
        raise ValueError(f"Invalid {field}")

    return value


def canonical_json(value):
    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    )


def hash_bytes(data):
    return hashlib.sha256(data).hexdigest()


def hash_file(path):
    digest = hashlib.sha256()

    with Path(path).open("rb") as handle:
        for chunk in iter(
            lambda: handle.read(1024 * 1024), b""
        ):
            digest.update(chunk)

    return digest.hexdigest()


class ForensicService:
    def __init__(self, database=None, vault=None):
        self.database = database or Database()
        self.vault = Path(
            vault if vault is not None else EVIDENCE_VAULT
        ).resolve()

        self.vault.mkdir(parents=True, exist_ok=True)
        self.database.initialize()

    def create_case(
        self,
        title,
        investigator,
        description=""
    ):
        title = required_text(title, "title")
        investigator = required_text(
            investigator, "investigator"
        )

        if not isinstance(description, str):
            raise ValueError("Invalid description")

        if len(description) > 10000:
            raise ValueError("Description too long")

        case_id = new_id("CASE")
        timestamp = utc_now()

        with self.database.transaction() as connection:
            connection.execute(
                """
                INSERT INTO cases
                (
                    id, title, description, investigator,
                    status, created_at, updated_at
                )
                VALUES (?, ?, ?, ?, 'OPEN', ?, ?)
                """,
                (
                    case_id,
                    title,
                    description,
                    investigator,
                    timestamp,
                    timestamp,
                ),
            )

        return self.get_case(case_id)

    def get_case(self, case_id):
        with self.database.read() as connection:
            row = connection.execute(
                "SELECT * FROM cases WHERE id = ?",
                (case_id,),
            ).fetchone()

        if row is None:
            raise KeyError("Case not found")

        return dict(row)

    def list_cases(self):
        with self.database.read() as connection:
            rows = connection.execute(
                """
                SELECT c.*,
                    (
                        SELECT COUNT(*)
                        FROM evidence e
                        WHERE e.case_id = c.id
                    ) AS evidence_count
                FROM cases c
                ORDER BY c.created_at DESC
                """
            ).fetchall()

        return [dict(row) for row in rows]

    def update_case_status(self, case_id, status):
        transitions = {
            "OPEN": {"INVESTIGATING"},
            "INVESTIGATING": {"CLOSED"},
            "CLOSED": set(),
        }

        with self.database.transaction() as connection:
            row = connection.execute(
                "SELECT status FROM cases WHERE id = ?",
                (case_id,),
            ).fetchone()

            if row is None:
                raise KeyError("Case not found")

            if status not in transitions[row["status"]]:
                raise ValueError("Invalid status transition")

            connection.execute(
                """
                UPDATE cases
                SET status = ?, updated_at = ?
                WHERE id = ?
                """,
                (status, utc_now(), case_id),
            )

        return self.get_case(case_id)

    def _append_custody(
        self,
        connection,
        evidence_id,
        action,
        actor,
        details
    ):
        action = required_text(action, "action")
        actor = required_text(actor, "actor")

        previous = connection.execute(
            """
            SELECT sequence, record_hash
            FROM custody_records
            WHERE evidence_id = ?
            ORDER BY sequence DESC
            LIMIT 1
            """,
            (evidence_id,),
        ).fetchone()

        sequence = (
            previous["sequence"] + 1 if previous else 1
        )

        previous_hash = (
            previous["record_hash"]
            if previous else GENESIS_HASH
        )

        payload = {
            "evidence_id": evidence_id,
            "sequence": sequence,
            "action": action,
            "actor": actor,
            "timestamp": utc_now(),
            "details": canonical_json(details),
            "previous_hash": previous_hash,
        }

        record_hash = hash_bytes(
            canonical_json(payload).encode("utf-8")
        )

        connection.execute(
            """
            INSERT INTO custody_records
            (
                evidence_id, sequence, action, actor,
                timestamp, details, previous_hash,
                record_hash
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                payload["evidence_id"],
                payload["sequence"],
                payload["action"],
                payload["actor"],
                payload["timestamp"],
                payload["details"],
                payload["previous_hash"],
                record_hash,
            ),
        )

        return record_hash

    def acquire_evidence(
        self,
        case_id,
        original_name,
        content,
        actor,
        source="Synthetic laboratory"
    ):
        original_name = required_text(
            original_name, "filename"
        )

        if (
            "/" in original_name
            or "\\" in original_name
            or ":" in original_name
            or original_name in {".", ".."}
            or any(ord(c) < 32 for c in original_name)
        ):
            raise ValueError("Unsafe filename")

        actor = required_text(actor, "actor")
        source = required_text(source, "source")

        if not isinstance(content, bytes):
            raise ValueError("Evidence must be bytes")

        if len(content) > MAX_EVIDENCE_SIZE:
            raise ValueError("Evidence exceeds size limit")

        evidence_id = new_id("EVD")
        stored_name = f"{evidence_id}.bin"
        destination = self.vault / stored_name

        digest = hash_bytes(content)
        timestamp = utc_now()
        created = False

        try:
            with self.database.transaction() as connection:
                case = connection.execute(
                    "SELECT status FROM cases WHERE id = ?",
                    (case_id,),
                ).fetchone()

                if case is None:
                    raise KeyError("Case not found")

                if case["status"] == "CLOSED":
                    raise ValueError("Case is closed")

                with destination.open("xb") as handle:
                    created = True
                    handle.write(content)

                if not hmac.compare_digest(
                    hash_file(destination), digest
                ):
                    raise IOError("Acquisition hash mismatch")

                connection.execute(
                    """
                    INSERT INTO evidence
                    (
                        id, case_id, original_name,
                        stored_name, sha256, size_bytes,
                        source, acquired_by, acquired_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        evidence_id,
                        case_id,
                        original_name,
                        stored_name,
                        digest,
                        len(content),
                        source,
                        actor,
                        timestamp,
                    ),
                )

                self._append_custody(
                    connection,
                    evidence_id,
                    "ACQUIRED",
                    actor,
                    {
                        "case_id": case_id,
                        "sha256": digest,
                        "size_bytes": len(content),
                        "original_name": original_name,
                        "source": source,
                    },
                )

        except BaseException:
            if created:
                destination.unlink(missing_ok=True)
            raise

        return self.get_evidence(evidence_id)

    def get_evidence(self, evidence_id):
        with self.database.read() as connection:
            row = connection.execute(
                "SELECT * FROM evidence WHERE id = ?",
                (evidence_id,),
            ).fetchone()

        if row is None:
            raise KeyError("Evidence not found")

        return dict(row)

    def list_evidence(self, case_id):
        self.get_case(case_id)

        with self.database.read() as connection:
            rows = connection.execute(
                """
                SELECT * FROM evidence
                WHERE case_id = ?
                ORDER BY acquired_at
                """,
                (case_id,),
            ).fetchall()

        return [dict(row) for row in rows]

    def verify_evidence(self, evidence_id, actor):
        actor = required_text(actor, "actor")
        evidence = self.get_evidence(evidence_id)

        expected_name = f"{evidence_id}.bin"

        if evidence["stored_name"] != expected_name:
            raise ValueError("Invalid evidence storage metadata")

        path = self.vault / expected_name
        actual_hash = None
        actual_size = None

        if (
            path.is_file()
            and not path.is_symlink()
            and path.resolve().parent == self.vault
        ):
            actual_hash = hash_file(path)
            actual_size = path.stat().st_size

        valid = (
            actual_hash is not None
            and hmac.compare_digest(
                actual_hash, evidence["sha256"]
            )
            and actual_size == evidence["size_bytes"]
        )

        result = {
            "evidence_id": evidence_id,
            "valid": valid,
            "expected_sha256": evidence["sha256"],
            "actual_sha256": actual_hash,
            "expected_size": evidence["size_bytes"],
            "actual_size": actual_size,
            "status": "VERIFIED" if valid else "TAMPERED",
        }

        with self.database.transaction() as connection:
            self._append_custody(
                connection,
                evidence_id,
                "VERIFIED" if valid else "TAMPER_DETECTED",
                actor,
                result,
            )

        return result

    def get_custody(self, evidence_id):
        self.get_evidence(evidence_id)

        with self.database.read() as connection:
            rows = connection.execute(
                """
                SELECT * FROM custody_records
                WHERE evidence_id = ?
                ORDER BY sequence
                """,
                (evidence_id,),
            ).fetchall()

        return [dict(row) for row in rows]

    def verify_custody(self, evidence_id):
        evidence = self.get_evidence(evidence_id)
        records = self.get_custody(evidence_id)

        previous_hash = GENESIS_HASH
        errors = []

        if not records:
            errors.append("Missing custody records")

        for index, record in enumerate(records, start=1):
            payload = {
                key: record[key]
                for key in (
                    "evidence_id",
                    "sequence",
                    "action",
                    "actor",
                    "timestamp",
                    "details",
                    "previous_hash",
                )
            }

            expected_hash = hash_bytes(
                canonical_json(payload).encode("utf-8")
            )

            if record["sequence"] != index:
                errors.append(
                    f"Sequence mismatch at record {index}"
                )

            if record["previous_hash"] != previous_hash:
                errors.append(
                    f"Broken chain at record {index}"
                )

            if not hmac.compare_digest(
                expected_hash, record["record_hash"]
            ):
                errors.append(
                    f"Record hash mismatch at record {index}"
                )

            previous_hash = record["record_hash"]

        if records:
            first = records[0]

            try:
                details = json.loads(first["details"])

                expected = {
                    "case_id": evidence["case_id"],
                    "sha256": evidence["sha256"],
                    "size_bytes": evidence["size_bytes"],
                    "original_name": evidence["original_name"],
                    "source": evidence["source"],
                }

                if (
                    first["action"] != "ACQUIRED"
                    or first["actor"] != evidence["acquired_by"]
                    or details != expected
                ):
                    errors.append(
                        "Acquisition metadata mismatch"
                    )
            except (ValueError, TypeError):
                errors.append("Invalid acquisition metadata")

        return {
            "evidence_id": evidence_id,
            "valid": not errors,
            "records_checked": len(records),
            "head_hash": previous_hash,
            "errors": errors,
        }
