from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

import pytest

from backend.app.core.database import Database

from backend.app.core.auth_config import (
    SESSION_LIFETIME,
    LOGIN_ATTEMPT_WINDOW,
    MAX_USERNAME_FAILURES,
    MAX_IP_FAILURES,
)

from backend.app.core.auth_crypto import (
    token_fingerprint,
    verify_password,
)

from backend.app.services.auth_service import (
    AuthService,
    AuthenticationError,
    RateLimitError,
    DuplicateUserError,
    timestamp,
    utc_now,
)


PASSWORD = "temporary-service-test-password"
IP = "127.0.0.1"


@pytest.fixture
def service(tmp_path):

    database = Database(
        tmp_path / "isolated-auth.db"
    )

    database.initialize()

    return AuthService(database)


@pytest.fixture
def user(service):

    return service.create_user(
        "test-admin",
        PASSWORD,
        "ADMIN",
    )


@pytest.fixture
def grant(service, user):

    return service.authenticate(
        user.username,
        PASSWORD,
        IP,
    )


@pytest.mark.parametrize(
    "role",
    ["ADMIN", "ANALYST", "VIEWER"],
)
def test_create_user(service, role):

    identity = service.create_user(
        "test-user",
        PASSWORD,
        role,
    )

    assert identity.role == role
    assert identity.username == "test-user"
    assert identity.id.startswith("USR-")


def test_password_storage(service, user):

    with service.database.read() as conn:

        row = conn.execute(
            """
            SELECT password_hash
            FROM auth_users
            WHERE id = ?
            """,
            (user.id,),
        ).fetchone()

    assert row["password_hash"] != PASSWORD

    assert verify_password(
        PASSWORD,
        row["password_hash"],
    )


def test_duplicate_user(service, user):

    with pytest.raises(DuplicateUserError):

        service.create_user(
            "TEST-ADMIN",
            PASSWORD,
            "VIEWER",
        )


def test_invalid_role(service):

    with pytest.raises(ValueError):

        service.create_user(
            "test-user",
            PASSWORD,
            "ROOT",
        )


def test_invalid_username(service):

    with pytest.raises(ValueError):

        service.create_user(
            "../admin",
            PASSWORD,
            "ADMIN",
        )


def test_invalid_password(service):

    with pytest.raises(ValueError):

        service.create_user(
            "test-user",
            "short",
            "ADMIN",
        )


def test_successful_login(grant, user):

    assert grant.identity == user
    assert len(grant.token) == 43
    assert len(grant.csrf_token) == 43


def test_invalid_password_login(service, user):

    with pytest.raises(AuthenticationError):

        service.authenticate(
            user.username,
            "incorrect-password",
            IP,
        )


def test_unknown_user(service):

    with pytest.raises(
        AuthenticationError,
        match="Invalid username or password",
    ):

        service.authenticate(
            "unknown-user",
            PASSWORD,
            IP,
        )


def test_inactive_user(service, user):

    with service.database.transaction() as conn:

        conn.execute(
            """
            UPDATE auth_users
            SET is_active = 0
            WHERE id = ?
            """,
            (user.id,),
        )

    with pytest.raises(AuthenticationError):

        service.authenticate(
            user.username,
            PASSWORD,
            IP,
        )


def test_session_fingerprints(service, grant):

    with service.database.read() as conn:

        row = conn.execute(
            "SELECT * FROM auth_sessions"
        ).fetchone()

    assert row["token_hash"] == token_fingerprint(
        grant.token
    )

    assert row["csrf_token_hash"] == token_fingerprint(
        grant.csrf_token
    )

    assert grant.token not in tuple(row)
    assert grant.csrf_token not in tuple(row)


def test_secret_repr_redacted(grant):

    assert grant.token not in repr(grant)
    assert grant.csrf_token not in repr(grant)


def test_session_lifetime(service, grant):

    with service.database.read() as conn:

        row = conn.execute(
            """
            SELECT created_at, expires_at
            FROM auth_sessions
            """
        ).fetchone()

    from datetime import datetime

    created = datetime.fromisoformat(
        row["created_at"]
    )

    expires = datetime.fromisoformat(
        row["expires_at"]
    )

    assert expires - created == SESSION_LIFETIME


def test_resolve_session(service, grant):

    assert service.resolve_session(
        grant.token
    ) == grant.identity


def test_invalid_session(service):

    with pytest.raises(AuthenticationError):

        service.resolve_session("invalid")


def test_unknown_session(service):

    from backend.app.core.auth_crypto import (
        generate_session_token,
    )

    with pytest.raises(AuthenticationError):

        service.resolve_session(
            generate_session_token()
        )


def expire_session(service, grant):

    now = utc_now()

    with service.database.transaction() as conn:

        conn.execute(
            """
            UPDATE auth_sessions
            SET created_at = ?,
                expires_at = ?
            WHERE token_hash = ?
            """,
            (
                timestamp(now - timedelta(hours=9)),
                timestamp(now - timedelta(hours=1)),
                token_fingerprint(grant.token),
            ),
        )


def test_expired_session(service, grant):

    expire_session(service, grant)

    with pytest.raises(AuthenticationError):

        service.resolve_session(grant.token)


def test_revoked_session(service, grant):

    assert service.revoke_session(grant.token)

    with pytest.raises(AuthenticationError):

        service.resolve_session(grant.token)


def test_repeated_revocation(service, grant):

    assert service.revoke_session(grant.token)
    assert not service.revoke_session(grant.token)


def test_invalid_revocation(service):

    assert not service.revoke_session("invalid")


def test_inactive_user_session(service, grant):

    with service.database.transaction() as conn:

        conn.execute(
            """
            UPDATE auth_users
            SET is_active = 0
            WHERE id = ?
            """,
            (grant.identity.id,),
        )

    with pytest.raises(AuthenticationError):

        service.resolve_session(grant.token)


def test_current_role_resolution(service, grant):

    with service.database.transaction() as conn:

        conn.execute(
            """
            UPDATE auth_users
            SET role = 'VIEWER'
            WHERE id = ?
            """,
            (grant.identity.id,),
        )

    assert service.resolve_session(
        grant.token
    ).role == "VIEWER"


def test_valid_csrf(service, grant):

    assert service.validate_csrf(
        grant.token,
        grant.csrf_token,
    )


def test_invalid_csrf(service, grant):

    assert not service.validate_csrf(
        grant.token,
        "invalid",
    )


def test_cross_session_csrf(service, grant):

    second = service.authenticate(
        grant.identity.username,
        PASSWORD,
        IP,
    )

    assert not service.validate_csrf(
        grant.token,
        second.csrf_token,
    )


def test_revoked_session_csrf(service, grant):

    service.revoke_session(grant.token)

    assert not service.validate_csrf(
        grant.token,
        grant.csrf_token,
    )


def test_expired_session_csrf(service, grant):

    expire_session(service, grant)

    assert not service.validate_csrf(
        grant.token,
        grant.csrf_token,
    )


def test_revoke_all_sessions(service, grant):

    second = service.authenticate(
        grant.identity.username,
        PASSWORD,
        IP,
    )

    assert service.revoke_user_sessions(
        grant.identity.id
    ) == 2

    for session in (grant, second):

        with pytest.raises(AuthenticationError):

            service.resolve_session(session.token)


def test_failed_attempt_persisted(service, user):

    with pytest.raises(AuthenticationError):

        service.authenticate(
            user.username,
            "wrong-password",
            IP,
        )

    with service.database.read() as conn:

        count = conn.execute(
            """
            SELECT COUNT(*)
            FROM auth_login_attempts
            WHERE successful = 0
            """
        ).fetchone()[0]

    assert count == 1


def test_username_rate_limit(service, user):

    for _ in range(MAX_USERNAME_FAILURES):

        with pytest.raises(AuthenticationError) as exc:

            service.authenticate(
                user.username,
                "wrong-password",
                IP,
            )

        assert not isinstance(
            exc.value,
            RateLimitError,
        )

    with pytest.raises(RateLimitError):

        service.authenticate(
            user.username,
            PASSWORD,
            "127.0.0.2",
        )


def test_ip_rate_limit(service):

    for index in range(MAX_IP_FAILURES):

        with pytest.raises(AuthenticationError) as exc:

            service.authenticate(
                f"unknown-{index}",
                PASSWORD,
                IP,
            )

        assert not isinstance(
            exc.value,
            RateLimitError,
        )

    with pytest.raises(RateLimitError):

        service.authenticate(
            "another-user",
            PASSWORD,
            IP,
        )


def test_rate_limit_window_expiry(service, user):

    old = timestamp(
        utc_now()
        - LOGIN_ATTEMPT_WINDOW
        - timedelta(seconds=1)
    )

    with service.database.transaction() as conn:

        for _ in range(MAX_USERNAME_FAILURES):

            conn.execute(
                """
                INSERT INTO auth_login_attempts(
                    username_key,
                    source_ip,
                    attempted_at,
                    successful
                )
                VALUES (?, ?, ?, 0)
                """,
                (user.username, IP, old),
            )

    grant = service.authenticate(
        user.username,
        PASSWORD,
        IP,
    )

    assert grant.identity == user


def test_successful_login_not_failure(service, user):

    service.authenticate(
        user.username,
        PASSWORD,
        IP,
    )

    with service.database.read() as conn:

        count = conn.execute(
            """
            SELECT COUNT(*)
            FROM auth_login_attempts
            WHERE successful = 0
            """
        ).fetchone()[0]

    assert count == 0


def test_concurrent_rate_limit(service, user):

    def attempt(index):

        try:

            service.authenticate(
                user.username,
                "wrong-password",
                f"127.0.0.{index + 1}",
            )

        except RateLimitError:
            return "BLOCKED"

        except AuthenticationError:
            return "REJECTED"

        return "UNEXPECTED_SUCCESS"

    with ThreadPoolExecutor(max_workers=8) as pool:

        results = list(
            pool.map(attempt, range(8))
        )

    assert results.count("REJECTED") == 5
    assert results.count("BLOCKED") == 3

    assert "UNEXPECTED_SUCCESS" not in results


def test_cleanup_expired_sessions(service, grant):

    expire_session(service, grant)

    result = service.cleanup_expired()

    assert result["expired_sessions_removed"] == 1

    with service.database.read() as conn:

        assert conn.execute(
            "SELECT COUNT(*) FROM auth_sessions"
        ).fetchone()[0] == 0


def test_cleanup_preserves_active_session(
    service,
    grant,
):

    result = service.cleanup_expired()

    assert result["expired_sessions_removed"] == 0

    assert service.resolve_session(
        grant.token
    ) == grant.identity


def test_cleanup_old_login_attempts(service):

    old = timestamp(
        utc_now()
        - LOGIN_ATTEMPT_WINDOW
        - timedelta(seconds=1)
    )

    with service.database.transaction() as conn:

        conn.execute(
            """
            INSERT INTO auth_login_attempts(
                username_key,
                source_ip,
                attempted_at,
                successful
            )
            VALUES (?, ?, ?, 0)
            """,
            ("old-user", IP, old),
        )

    result = service.cleanup_expired()

    assert result["old_login_attempts_removed"] == 1
