import secrets
import sqlite3
import uuid

from dataclasses import dataclass, field
from datetime import datetime, timezone
from functools import lru_cache

from backend.app.core.database import Database

from backend.app.core.auth_config import (
    ROLES,
    SESSION_LIFETIME,
    LOGIN_ATTEMPT_WINDOW,
    MAX_USERNAME_FAILURES,
    MAX_IP_FAILURES,
    MAX_PASSWORD_LENGTH,
)

from backend.app.core.auth_crypto import (
    normalize_username,
    hash_password,
    verify_password,
    password_needs_rehash,
    generate_session_token,
    generate_csrf_token,
    token_fingerprint,
    verify_token,
)


class AuthenticationError(Exception):
    pass


class RateLimitError(AuthenticationError):
    pass


class DuplicateUserError(ValueError):
    pass


@dataclass(frozen=True)
class Identity:
    id: str
    username: str
    role: str


@dataclass(frozen=True)
class SessionGrant:
    identity: Identity
    token: str = field(repr=False)
    csrf_token: str = field(repr=False)
    expires_at: str


def utc_now():
    return datetime.now(timezone.utc)


def timestamp(value):
    return value.isoformat(timespec="microseconds")


@lru_cache(maxsize=1)
def dummy_password_hash():
    return hash_password(
        secrets.token_urlsafe(32)
    )


class AuthService:

    def __init__(self, database: Database):
        self.database = database

        # Initialize dummy hash before login processing.
        dummy_password_hash()

    @staticmethod
    def _identity(row):
        return Identity(
            id=row["id"],
            username=row["username"],
            role=row["role"],
        )

    def create_user(
        self,
        username: str,
        password: str,
        role: str,
    ) -> Identity:

        username = normalize_username(username)

        if role not in ROLES:
            raise ValueError("Invalid user role")

        encoded = hash_password(password)

        user_id = "USR-" + uuid.uuid4().hex

        now = timestamp(utc_now())

        with self.database.transaction() as connection:

            existing = connection.execute(
                """
                SELECT id
                FROM auth_users
                WHERE username = ?
                """,
                (username,),
            ).fetchone()

            if existing is not None:
                raise DuplicateUserError(
                    "Username already exists"
                )

            connection.execute(
                """
                INSERT INTO auth_users(
                    id,
                    username,
                    password_hash,
                    role,
                    is_active,
                    created_at,
                    updated_at
                )
                VALUES (?, ?, ?, ?, 1, ?, ?)
                """,
                (
                    user_id,
                    username,
                    encoded,
                    role,
                    now,
                    now,
                ),
            )

        return Identity(
            id=user_id,
            username=username,
            role=role,
        )

    def authenticate(
        self,
        username: str,
        password: str,
        source_ip: str,
    ) -> SessionGrant:

        try:
            username_key = normalize_username(username)
            valid_username = True

        except ValueError:
            username_key = "<invalid>"
            valid_username = False

        if not isinstance(source_ip, str):
            raise ValueError("Invalid source IP")

        source_ip = source_ip.strip()

        if not source_ip or len(source_ip) > 128:
            raise ValueError("Invalid source IP")

        password_valid = (
            isinstance(password, str)
            and len(password) <= MAX_PASSWORD_LENGTH
        )

        candidate = (
            password
            if password_valid
            else "invalid-credential-placeholder"
        )

        grant = None
        blocked = False

        # BEGIN IMMEDIATE serializes login decisions.
        # Failed attempts must commit before raising errors.
        with self.database.transaction() as connection:

            now = utc_now()

            cutoff = timestamp(
                now - LOGIN_ATTEMPT_WINDOW
            )

            connection.execute(
                """
                DELETE FROM auth_login_attempts
                WHERE attempted_at <= ?
                """,
                (cutoff,),
            )

            username_failures = connection.execute(
                """
                SELECT COUNT(*)
                FROM auth_login_attempts
                WHERE username_key = ?
                  AND successful = 0
                  AND attempted_at > ?
                """,
                (username_key, cutoff),
            ).fetchone()[0]

            ip_failures = connection.execute(
                """
                SELECT COUNT(*)
                FROM auth_login_attempts
                WHERE source_ip = ?
                  AND successful = 0
                  AND attempted_at > ?
                """,
                (source_ip, cutoff),
            ).fetchone()[0]

            if (
                username_failures >= MAX_USERNAME_FAILURES
                or ip_failures >= MAX_IP_FAILURES
            ):
                blocked = True

            else:

                row = None

                if valid_username:
                    row = connection.execute(
                        """
                        SELECT *
                        FROM auth_users
                        WHERE username = ?
                        """,
                        (username_key,),
                    ).fetchone()

                encoded = (
                    row["password_hash"]
                    if row is not None
                    else dummy_password_hash()
                )

                password_matches = verify_password(
                    candidate,
                    encoded,
                )

                authenticated = (
                    valid_username
                    and password_valid
                    and row is not None
                    and row["is_active"] == 1
                    and password_matches
                )

                connection.execute(
                    """
                    INSERT INTO auth_login_attempts(
                        username_key,
                        source_ip,
                        attempted_at,
                        successful
                    )
                    VALUES (?, ?, ?, ?)
                    """,
                    (
                        username_key,
                        source_ip,
                        timestamp(utc_now()),
                        int(authenticated),
                    ),
                )

                if authenticated:

                    if password_needs_rehash(encoded):

                        connection.execute(
                            """
                            UPDATE auth_users
                            SET password_hash = ?,
                                updated_at = ?
                            WHERE id = ?
                            """,
                            (
                                hash_password(password),
                                timestamp(utc_now()),
                                row["id"],
                            ),
                        )

                    issued_at = utc_now()

                    expires_at = timestamp(
                        issued_at + SESSION_LIFETIME
                    )

                    token = generate_session_token()

                    csrf_token = generate_csrf_token()

                    connection.execute(
                        """
                        INSERT INTO auth_sessions(
                            token_hash,
                            user_id,
                            csrf_token_hash,
                            created_at,
                            expires_at
                        )
                        VALUES (?, ?, ?, ?, ?)
                        """,
                        (
                            token_fingerprint(token),
                            row["id"],
                            token_fingerprint(csrf_token),
                            timestamp(issued_at),
                            expires_at,
                        ),
                    )

                    grant = SessionGrant(
                        identity=self._identity(row),
                        token=token,
                        csrf_token=csrf_token,
                        expires_at=expires_at,
                    )

        if blocked:
            raise RateLimitError(
                "Too many login attempts. Try again later."
            )

        if grant is None:
            raise AuthenticationError(
                "Invalid username or password"
            )

        return grant

    def _active_session(
        self,
        connection,
        token: str,
    ):

        try:
            fingerprint = token_fingerprint(token)

        except ValueError:
            return None

        return connection.execute(
            """
            SELECT
                u.id,
                u.username,
                u.role,
                s.csrf_token_hash,
                s.expires_at
            FROM auth_sessions AS s
            JOIN auth_users AS u
                ON u.id = s.user_id
            WHERE s.token_hash = ?
              AND s.revoked_at IS NULL
              AND s.expires_at > ?
              AND u.is_active = 1
            """,
            (
                fingerprint,
                timestamp(utc_now()),
            ),
        ).fetchone()

    def resolve_session(
        self,
        token: str,
    ) -> Identity:

        with self.database.read() as connection:

            row = self._active_session(
                connection,
                token,
            )

            if row is None:
                raise AuthenticationError(
                    "Authentication required"
                )

            return self._identity(row)

    def validate_csrf(
        self,
        token: str,
        csrf_token: str,
    ) -> bool:

        with self.database.read() as connection:

            row = self._active_session(
                connection,
                token,
            )

            if row is None:
                return False

            return verify_token(
                csrf_token,
                row["csrf_token_hash"],
            )

    def revoke_session(
        self,
        token: str,
    ) -> bool:

        try:
            fingerprint = token_fingerprint(token)

        except ValueError:
            return False

        with self.database.transaction() as connection:

            result = connection.execute(
                """
                UPDATE auth_sessions
                SET revoked_at = ?
                WHERE token_hash = ?
                  AND revoked_at IS NULL
                """,
                (
                    timestamp(utc_now()),
                    fingerprint,
                ),
            )

            return result.rowcount == 1

    def revoke_user_sessions(
        self,
        user_id: str,
    ) -> int:

        with self.database.transaction() as connection:

            result = connection.execute(
                """
                UPDATE auth_sessions
                SET revoked_at = ?
                WHERE user_id = ?
                  AND revoked_at IS NULL
                """,
                (
                    timestamp(utc_now()),
                    user_id,
                ),
            )

            return result.rowcount

    def cleanup_expired(self) -> dict:

        now = utc_now()

        cutoff = timestamp(
            now - LOGIN_ATTEMPT_WINDOW
        )

        with self.database.transaction() as connection:

            sessions = connection.execute(
                """
                DELETE FROM auth_sessions
                WHERE expires_at <= ?
                """,
                (timestamp(now),),
            ).rowcount

            attempts = connection.execute(
                """
                DELETE FROM auth_login_attempts
                WHERE attempted_at <= ?
                """,
                (cutoff,),
            ).rowcount

        return {
            "expired_sessions_removed": sessions,
            "old_login_attempts_removed": attempts,
        }
