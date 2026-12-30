"""Unit tests for bcrypt hashing and JWT security (no database required)."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

import jwt
import pytest

from app.core.config import get_settings
from app.core.errors import AppError
from app.core.security import (
    BCRYPT_MAX_PASSWORD_BYTES,
    BCRYPT_ROUNDS,
    DUMMY_PASSWORD_HASH,
    TOKEN_AUDIENCE_TYPE,
    TOKEN_TYPE,
    create_access_token,
    decode_access_token,
    hash_password,
    verify_dummy_password,
    verify_password,
)

USER_ID = uuid.uuid4()


def test_hash_password_uses_bcrypt_with_unique_salts() -> None:
    first = hash_password("patient123")
    second = hash_password("patient123")

    assert first != second
    assert first.startswith(f"$2b${BCRYPT_ROUNDS:02d}$")
    assert len(first) == 60
    assert verify_password("patient123", first) is True
    assert verify_password("patient123", second) is True
    assert verify_password("wrong", first) is False


def test_password_longer_than_72_bytes_is_rejected() -> None:
    too_long = "a" * (BCRYPT_MAX_PASSWORD_BYTES + 1)
    with pytest.raises(ValueError):
        hash_password(too_long)
    assert verify_password(too_long, DUMMY_PASSWORD_HASH) is False


def test_verify_password_handles_malformed_hash() -> None:
    assert verify_password("secret", "not-a-bcrypt-hash") is False
    assert verify_password("secret", "") is False


def test_dummy_hash_is_a_valid_bcrypt_hash_and_rejects_guesses() -> None:
    assert DUMMY_PASSWORD_HASH.startswith(f"$2b${BCRYPT_ROUNDS:02d}$")
    assert len(DUMMY_PASSWORD_HASH) == 60
    assert verify_dummy_password("patient123") is False
    assert verify_dummy_password("secretariat123") is False


def test_access_token_contains_expected_claims() -> None:
    now = datetime.now(UTC)
    token = create_access_token(USER_ID, "PATIENT", now=now)

    header = jwt.get_unverified_header(token)
    assert header["alg"] == "HS256"
    assert TOKEN_TYPE == "bearer"

    claims = decode_access_token(token)
    assert claims.sub == USER_ID
    assert claims.role == "PATIENT"

    unverified = jwt.decode(token, options={"verify_signature": False})
    assert unverified["typ"] == TOKEN_AUDIENCE_TYPE
    assert unverified["exp"] - unverified["iat"] == (
        get_settings().access_token_expire_minutes * 60
    )


def test_access_token_expiration_is_configurable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("ACCESS_TOKEN_EXPIRE_MINUTES", "5")
    get_settings.cache_clear()
    try:
        token = create_access_token(USER_ID, "SECRETARY")
        unverified = jwt.decode(token, options={"verify_signature": False})
        assert unverified["exp"] - unverified["iat"] == 300
        assert decode_access_token(token).role == "SECRETARY"
    finally:
        get_settings.cache_clear()


@pytest.mark.parametrize("minutes", [-1, 0])
def test_expired_token_is_rejected(minutes: int) -> None:
    token = create_access_token(
        USER_ID,
        "PATIENT",
        expires_minutes=minutes,
        now=datetime.now(UTC),
    )
    with pytest.raises(AppError) as exc_info:
        decode_access_token(token)
    assert exc_info.value.status_code == 401


def test_token_signed_with_wrong_secret_is_rejected() -> None:
    now = datetime.now(UTC)
    token = jwt.encode(
        {
            "sub": str(USER_ID),
            "role": "PATIENT",
            "typ": TOKEN_AUDIENCE_TYPE,
            "iat": int(now.timestamp()),
            "exp": int(now.timestamp()) + 60,
        },
        "a-completely-different-secret-with-enough-length-1234567890",
        algorithm="HS256",
    )
    with pytest.raises(AppError) as exc_info:
        decode_access_token(token)
    assert exc_info.value.status_code == 401


def test_token_with_none_algorithm_is_rejected() -> None:
    token = jwt.encode(
        {"sub": str(USER_ID), "role": "PATIENT", "typ": TOKEN_AUDIENCE_TYPE},
        key="",
        algorithm="none",
    )
    with pytest.raises(AppError) as exc_info:
        decode_access_token(token)
    assert exc_info.value.status_code == 401


@pytest.mark.parametrize(
    "overrides",
    [
        {"typ": "refresh"},
        {"role": "ADMIN"},
        {"sub": "not-a-uuid"},
    ],
)
def test_token_with_invalid_claims_is_rejected(overrides: dict[str, object]) -> None:
    now = datetime.now(UTC)
    payload: dict[str, object] = {
        "sub": str(USER_ID),
        "role": "PATIENT",
        "typ": TOKEN_AUDIENCE_TYPE,
        "iat": int(now.timestamp()),
        "exp": int(now.timestamp()) + 60,
    }
    payload.update(overrides)
    token = jwt.encode(payload, get_settings().jwt_secret, algorithm="HS256")
    with pytest.raises(AppError) as exc_info:
        decode_access_token(token)
    assert exc_info.value.status_code == 401


def test_token_missing_required_claim_is_rejected() -> None:
    now = datetime.now(UTC)
    token = jwt.encode(
        {
            "sub": str(USER_ID),
            "role": "PATIENT",
            "iat": int(now.timestamp()),
            "exp": int(now.timestamp()) + 60,
        },
        get_settings().jwt_secret,
        algorithm="HS256",
    )
    with pytest.raises(AppError) as exc_info:
        decode_access_token(token)
    assert exc_info.value.status_code == 401


def test_token_with_future_issued_at_is_rejected() -> None:
    now = datetime.now(UTC)
    token = jwt.encode(
        {
            "sub": str(USER_ID),
            "role": "PATIENT",
            "typ": TOKEN_AUDIENCE_TYPE,
            "iat": int(now.timestamp()) + 3600,
            "exp": int(now.timestamp()) + 7200,
        },
        get_settings().jwt_secret,
        algorithm="HS256",
    )
    with pytest.raises(AppError) as exc_info:
        decode_access_token(token)
    assert exc_info.value.status_code == 401
