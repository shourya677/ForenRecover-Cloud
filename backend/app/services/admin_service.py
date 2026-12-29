import json

from datetime import datetime, timezone
from uuid import uuid4

from backend.app.core.auth_crypto import (
    normalize_username,
    hash_password,
)

from backend.app.services.audit_service import (
    sanitize_details,
)


class ProvisioningError(RuntimeError):
    pass


class AdminService:

    def __init__(self, database):

        self.database = database

    def provision_initial_admin(
        self,
        username: str,
        password: str,
    ) -> dict:

        username = normalize_username(username)

        encoded = hash_password(password)

        user_id = f"USR-{uuid4().hex}"

        now = datetime.now(
            timezone.utc
        ).isoformat(timespec="microseconds")

        details = sanitize_details({
            "target_user_id": user_id,
            "role": "ADMIN",
            "is_active": True,
        })

        with self.database.transaction() as conn:

            count = conn.execute(
                "SELECT COUNT(*) FROM auth_users"
            ).fetchone()[0]

            if count != 0:

                raise ProvisioningError(
                    "Initial provisioning is disabled "
                    "because user accounts already exist."
                )

            conn.execute(
                """
                INSERT INTO auth_users (
                    id,
                    username,
                    password_hash,
                    role,
                    is_active,
                    created_at,
                    updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    user_id,
                    username,
                    encoded,
                    "ADMIN",
                    1,
                    now,
                    now,
                ),
            )

            conn.execute(
                """
                INSERT INTO security_audit_logs (
                    user_id,
                    action,
                    outcome,
                    timestamp,
                    source_ip,
                    details
                )
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    None,
                    "USER_CREATED",
                    "SUCCESS",
                    now,
                    "",
                    json.dumps(
                        details,
                        sort_keys=True,
                        separators=(",", ":"),
                        ensure_ascii=False,
                        allow_nan=False,
                    ),
                ),
            )

        return {
            "id": user_id,
            "username": username,
            "role": "ADMIN",
            "is_active": True,
            "created_at": now,
            "updated_at": now,
        }
