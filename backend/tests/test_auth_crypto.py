import hashlib

import pytest

from backend.app.core.auth_crypto import (
    normalize_username,
    validate_password,
    hash_password,
    verify_password,
    password_needs_rehash,
    generate_session_token,
    generate_csrf_token,
    token_fingerprint,
    verify_token,
)


PASSWORD = "temporary-crypto-test-password"


@pytest.fixture(scope="module")
def encoded_password():
    return hash_password(PASSWORD)


def test_username_normalization():
    assert normalize_username(
        "  Test-Admin  "
    ) == "test-admin"


@pytest.mark.parametrize(
    "username",
    [
        "",
        "ab",
        "a" * 65,
        "test admin",
        "../admin",
        "@admin",
        "admin/test",
        "admin\\test",
        None,
    ],
)
def test_invalid_username(username):
    with pytest.raises(ValueError):
        normalize_username(username)


@pytest.mark.parametrize(
    "password",
    [
        "",
        "short",
        " " * 12,
        "a" * 129,
        None,
    ],
)
def test_invalid_password(password):
    with pytest.raises(ValueError):
        validate_password(password)


def test_minimum_password_length():
    validate_password("a" * 12)


def test_maximum_password_length():
    validate_password("a" * 128)


def test_argon2id_format(encoded_password):
    assert encoded_password.startswith(
        "$argon2id$"
    )


def test_argon2id_parameters(encoded_password):
    assert "m=65536,t=3,p=4" in encoded_password


def test_plaintext_not_stored(encoded_password):
    assert PASSWORD not in encoded_password


def test_correct_password(encoded_password):
    assert verify_password(
        PASSWORD,
        encoded_password,
    )


def test_incorrect_password(encoded_password):
    assert not verify_password(
        "incorrect-password",
        encoded_password,
    )


def test_password_whitespace_preserved():
    encoded = hash_password(
        " temporary-password "
    )

    assert verify_password(
        " temporary-password ",
        encoded,
    )

    assert not verify_password(
        "temporary-password",
        encoded,
    )


def test_unique_password_salts(encoded_password):
    second = hash_password(PASSWORD)

    assert encoded_password != second

    assert verify_password(PASSWORD, second)


def test_invalid_hash():
    assert not verify_password(
        PASSWORD,
        "invalid-hash",
    )


def test_malformed_argon2_hash():
    assert not verify_password(
        PASSWORD,
        "$argon2id$invalid",
    )


def test_oversized_password(encoded_password):
    assert not verify_password(
        "a" * 129,
        encoded_password,
    )


def test_current_hash_parameters(encoded_password):
    assert not password_needs_rehash(
        encoded_password
    )


def test_session_token_length():
    assert len(generate_session_token()) == 43


def test_csrf_token_length():
    assert len(generate_csrf_token()) == 43


def test_unique_session_tokens():
    tokens = {
        generate_session_token()
        for _ in range(1000)
    }

    assert len(tokens) == 1000


def test_independent_csrf_tokens():
    assert (
        generate_session_token()
        != generate_csrf_token()
    )


def test_sha256_fingerprint():
    token = generate_session_token()

    expected = hashlib.sha256(
        token.encode("ascii")
    ).hexdigest()

    assert token_fingerprint(token) == expected


def test_fingerprint_length():
    assert len(
        token_fingerprint(
            generate_session_token()
        )
    ) == 64


def test_correct_token():
    token = generate_session_token()

    assert verify_token(
        token,
        token_fingerprint(token),
    )


def test_incorrect_token():
    token = generate_session_token()
    other = generate_session_token()

    assert not verify_token(
        other,
        token_fingerprint(token),
    )


@pytest.mark.parametrize(
    "token",
    [
        "",
        "short",
        "a" * 44,
        "!" * 43,
        None,
    ],
)
def test_invalid_token_format(token):
    with pytest.raises(ValueError):
        token_fingerprint(token)


def test_invalid_expected_fingerprint():
    assert not verify_token(
        generate_session_token(),
        "invalid",
    )


def test_malformed_token_verification():
    assert not verify_token(
        "invalid",
        "a" * 64,
    )
