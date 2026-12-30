"""Passwords at and past the limit bcrypt can actually hash.

bcrypt only looks at the first 72 bytes. Before this, a 100-character password
was either truncated (so its last 28 characters never counted, and a second
password sharing the first 72 bytes would have been accepted) or, on bcrypt 5,
raised straight out of the login request as a 500. These tests pin the rule down
at both ends.
"""

import pytest

from shared.security import (
    BCRYPT_MAX_PASSWORD_BYTES,
    PasswordTooLongError,
    hash_password,
    verify_password,
)

# 'a' and 'b' are one byte each, so length in characters equals length in bytes.
AT_LIMIT = "a" * BCRYPT_MAX_PASSWORD_BYTES
OVER_LIMIT = "a" * BCRYPT_MAX_PASSWORD_BYTES + "b"


def test_a_password_exactly_at_the_limit_is_hashed_and_verifies():
    hashed = hash_password(AT_LIMIT)

    assert verify_password(AT_LIMIT, hashed) is True
    assert verify_password(AT_LIMIT[:-1] + "c", hashed) is False


def test_a_longer_password_is_refused_instead_of_silently_truncated():
    with pytest.raises(PasswordTooLongError):
        hash_password(OVER_LIMIT)


def test_verifying_a_too_long_password_is_a_mismatch_not_a_crash():
    """A login attempt with an over-long password fails like any wrong password."""
    hashed = hash_password(AT_LIMIT)

    assert verify_password(OVER_LIMIT, hashed) is False


def test_the_limit_is_counted_in_bytes_not_characters():
    # 'é' is two bytes in UTF-8, so 36 of them sit exactly at the limit and 37 go
    # past it while still being short in characters.
    thirty_six = "é" * (BCRYPT_MAX_PASSWORD_BYTES // 2)
    thirty_seven = "é" * (BCRYPT_MAX_PASSWORD_BYTES // 2 + 1)

    assert verify_password(thirty_six, hash_password(thirty_six)) is True
    with pytest.raises(PasswordTooLongError):
        hash_password(thirty_seven)
