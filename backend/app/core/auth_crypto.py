import hashlib
import hmac
import re
import secrets

from argon2 import PasswordHasher, Type
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
)

from backend.app.core.auth_config import (
    ARGON2_TIME_COST,
    ARGON2_MEMORY_COST,
    ARGON2_PARALLELISM,
    ARGON2_HASH_LENGTH,
    ARGON2_SALT_LENGTH,
    MIN_USERNAME_LENGTH,
    MAX_USERNAME_LENGTH,
    MIN_PASSWORD_LENGTH,
    MAX_PASSWORD_LENGTH,
    SESSION_TOKEN_BYTES,
    CSRF_TOKEN_BYTES,
)


PASSWORD_HASHER = PasswordHasher(
    time_cost=ARGON2_TIME_COST,
    memory_cost=ARGON2_MEMORY_COST,
    parallelism=ARGON2_PARALLELISM,
    hash_len=ARGON2_HASH_LENGTH,
    salt_len=ARGON2_SALT_LENGTH,
    type=Type.ID,
)


def normalize_username(username: str) -> str:

    if not isinstance(username, str):
        raise ValueError("Invalid username")

    username = username.strip().lower()

    if not (
        MIN_USERNAME_LENGTH
        <= len(username)
        <= MAX_USERNAME_LENGTH
    ):
        raise ValueError("Invalid username length")

    if not re.fullmatch(
        r"[a-z0-9][a-z0-9_.-]*",
        username,
        flags=re.ASCII,
    ):
        raise ValueError("Invalid username characters")

    return username


def validate_password(password: str) -> None:

    if not isinstance(password, str):
        raise ValueError("Invalid password")

    if not (
        MIN_PASSWORD_LENGTH
        <= len(password)
        <= MAX_PASSWORD_LENGTH
    ):
        raise ValueError(
            "Password must contain 12 to 128 characters"
        )

    if not password.strip():
        raise ValueError("Password cannot be blank")


def hash_password(password: str) -> str:

    validate_password(password)

    return PASSWORD_HASHER.hash(password)


def verify_password(
    password: str,
    password_hash: str,
) -> bool:

    if not isinstance(password, str):
        return False

    if len(password) > MAX_PASSWORD_LENGTH:
        return False

    if not isinstance(password_hash, str):
        return False

    if not password_hash.startswith("$argon2id$"):
        return False

    try:
        return PASSWORD_HASHER.verify(
            password_hash,
            password,
        )

    except (
        VerificationError,
        InvalidHashError,
        ValueError,
    ):
        return False


def password_needs_rehash(
    password_hash: str,
) -> bool:

    return PASSWORD_HASHER.check_needs_rehash(
        password_hash
    )


def generate_session_token() -> str:

    return secrets.token_urlsafe(
        SESSION_TOKEN_BYTES
    )


def generate_csrf_token() -> str:

    return secrets.token_urlsafe(
        CSRF_TOKEN_BYTES
    )


def token_fingerprint(token: str) -> str:

    if not isinstance(token, str):
        raise ValueError("Invalid token")

    if not re.fullmatch(
        r"[A-Za-z0-9_-]{43}",
        token,
        flags=re.ASCII,
    ):
        raise ValueError("Invalid token format")

    return hashlib.sha256(
        token.encode("ascii")
    ).hexdigest()


def verify_token(
    token: str,
    expected_fingerprint: str,
) -> bool:

    if not isinstance(expected_fingerprint, str):
        return False

    if not re.fullmatch(
        r"[0-9a-f]{64}",
        expected_fingerprint,
    ):
        return False

    try:
        actual = token_fingerprint(token)

    except ValueError:
        return False

    return hmac.compare_digest(
        actual,
        expected_fingerprint,
    )
