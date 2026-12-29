import json
import sqlite3

from datetime import datetime, timezone
from uuid import uuid4

from backend.app.core.auth_crypto import (
    normalize_username,
    hash_password,
)

from backend.app.core.auth_config import ROLES

from backend.app.services.audit_service import (
    sanitize_details,
)


class UserNotFoundError(LookupError):
    pass


class UserConflictError(RuntimeError):
    pass


class UserPermissionError(PermissionError):
    pass


def utc_timestamp():

    return datetime.now(
        timezone.utc
    ).isoformat(timespec="microseconds")


class UserManagementService:

    def __init__(self, database):

        self.database = database


    @staticmethod
    def _require_admin(conn, actor_id):

        row = conn.execute(
            """
            SELECT id, role, is_active
            FROM auth_users
            WHERE id = ?
            """,
            (actor_id,),
        ).fetchone()

        if (
            row is None
            or row["role"] != "ADMIN"
            or row["is_active"] != 1
        ):

            raise UserPermissionError(
                "Active administrator required."
            )


    @staticmethod
    def _get_user(conn, user_id):

        row = conn.execute(
            """
            SELECT
                id,
                username,
                role,
                is_active,
                created_at,
                updated_at
            FROM auth_users
            WHERE id = ?
            """,
            (user_id,),
        ).fetchone()

        if row is None:

            raise UserNotFoundError(
                "User account not found."
            )

        result = dict(row)

        result["is_active"] = bool(
            result["is_active"]
        )

        return result


    @staticmethod
    def _validate_role(role):

        if not isinstance(role, str) or role not in ROLES:

            raise ValueError(
                "Invalid user role."
            )


    @staticmethod
    def _active_admin_count(conn):

        return conn.execute(
            """
            SELECT COUNT(*)
            FROM auth_users
            WHERE role = 'ADMIN'
              AND is_active = 1
            """
        ).fetchone()[0]


    @staticmethod
    def _revoke_sessions(conn, user_id, now):

        result = conn.execute(
            """
            UPDATE auth_sessions
            SET revoked_at = ?
            WHERE user_id = ?
              AND revoked_at IS NULL
            """,
            (now, user_id),
        )

        return result.rowcount


    @staticmethod
    def _audit(
        conn,
        actor_id,
        action,
        details,
        now,
    ):

        metadata = sanitize_details(details)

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
                actor_id,
                action,
                "SUCCESS",
                now,
                "",
                json.dumps(
                    metadata,
                    sort_keys=True,
                    separators=(",", ":"),
                    ensure_ascii=False,
                    allow_nan=False,
                ),
            ),
        )


    def list_users(self, actor_id):

        with self.database.read() as conn:

            conn.execute("BEGIN")

            self._require_admin(conn, actor_id)

            rows = conn.execute(
                """
                SELECT
                    id,
                    username,
                    role,
                    is_active,
                    created_at,
                    updated_at
                FROM auth_users
                ORDER BY username, id
                """
            ).fetchall()

            users = []

            for row in rows:

                item = dict(row)

                item["is_active"] = bool(
                    item["is_active"]
                )

                users.append(item)

            return users


    def create_user(
        self,
        actor_id,
        username,
        password,
        role,
    ):

        username = normalize_username(username)

        self._validate_role(role)

        with self.database.read() as conn:

            self._require_admin(conn, actor_id)

        encoded = hash_password(password)

        user_id = f"USR-{uuid4().hex}"

        with self.database.transaction() as conn:

            self._require_admin(conn, actor_id)

            now = utc_timestamp()

            existing = conn.execute(
                """
                SELECT id
                FROM auth_users
                WHERE username = ?
                """,
                (username,),
            ).fetchone()

            if existing is not None:

                raise UserConflictError(
                    "Username already exists."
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
                    role,
                    1,
                    now,
                    now,
                ),
            )

            self._audit(
                conn,
                actor_id,
                "USER_CREATED",
                {
                    "target_user_id": user_id,
                    "role": role,
                    "is_active": True,
                },
                now,
            )

            return self._get_user(
                conn,
                user_id,
            )


    def update_role(
        self,
        actor_id,
        user_id,
        role,
    ):

        self._validate_role(role)

        with self.database.transaction() as conn:

            self._require_admin(conn, actor_id)

            user = self._get_user(
                conn,
                user_id,
            )

            if actor_id == user_id:

                raise UserConflictError(
                    "Cannot change your own role."
                )

            if user["role"] == role:

                return {
                    "user": user,
                    "changed": False,
                    "sessions_revoked": 0,
                }

            if (
                user["role"] == "ADMIN"
                and user["is_active"]
                and role != "ADMIN"
                and self._active_admin_count(conn) <= 1
            ):

                raise UserConflictError(
                    "Cannot demote the last active administrator."
                )

            now = utc_timestamp()

            conn.execute(
                """
                UPDATE auth_users
                SET role = ?,
                    updated_at = ?
                WHERE id = ?
                """,
                (role, now, user_id),
            )

            revoked = self._revoke_sessions(
                conn,
                user_id,
                now,
            )

            self._audit(
                conn,
                actor_id,
                "USER_ROLE_UPDATED",
                {
                    "target_user_id": user_id,
                    "previous_role": user["role"],
                    "new_role": role,
                    "sessions_revoked": revoked,
                },
                now,
            )

            return {
                "user": self._get_user(
                    conn,
                    user_id,
                ),
                "changed": True,
                "sessions_revoked": revoked,
            }


    def update_status(
        self,
        actor_id,
        user_id,
        is_active,
    ):

        if type(is_active) is not bool:

            raise ValueError(
                "Account status must be boolean."
            )

        with self.database.transaction() as conn:

            self._require_admin(conn, actor_id)

            user = self._get_user(
                conn,
                user_id,
            )

            if actor_id == user_id:

                raise UserConflictError(
                    "Cannot change your own account status."
                )

            if user["is_active"] == is_active:

                return {
                    "user": user,
                    "changed": False,
                    "sessions_revoked": 0,
                }

            if (
                user["role"] == "ADMIN"
                and user["is_active"]
                and not is_active
                and self._active_admin_count(conn) <= 1
            ):

                raise UserConflictError(
                    "Cannot deactivate the last active administrator."
                )

            now = utc_timestamp()

            conn.execute(
                """
                UPDATE auth_users
                SET is_active = ?,
                    updated_at = ?
                WHERE id = ?
                """,
                (int(is_active), now, user_id),
            )

            revoked = self._revoke_sessions(
                conn,
                user_id,
                now,
            )

            self._audit(
                conn,
                actor_id,
                "USER_STATUS_UPDATED",
                {
                    "target_user_id": user_id,
                    "is_active": is_active,
                    "sessions_revoked": revoked,
                },
                now,
            )

            return {
                "user": self._get_user(
                    conn,
                    user_id,
                ),
                "changed": True,
                "sessions_revoked": revoked,
            }
