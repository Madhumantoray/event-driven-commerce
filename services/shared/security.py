import bcrypt
import jwt
from datetime import datetime, timedelta, timezone

# bcrypt reads at most the first 72 bytes of a password. Older releases quietly
# ignored the rest, newer ones refuse the input outright, and either way the
# 73rd byte never counts: two different passwords that share their first 72
# bytes would be the same password. The limit is in bytes rather than characters
# because a password written in a non-Latin script costs several bytes per
# character in UTF-8.
BCRYPT_MAX_PASSWORD_BYTES = 72


class PasswordTooLongError(ValueError):
    """A password bcrypt cannot hash without dropping part of it."""


def _encode_password(password: str) -> bytes:
    encoded = password.encode("utf-8")
    if len(encoded) > BCRYPT_MAX_PASSWORD_BYTES:
        raise PasswordTooLongError(
            f"Password must be at most {BCRYPT_MAX_PASSWORD_BYTES} bytes of UTF-8 "
            f"(this one is {len(encoded)})."
        )
    return encoded


def hash_password(password: str) -> str:
    return bcrypt.hashpw(_encode_password(password), bcrypt.gensalt()).decode("utf-8")

def verify_password(password: str, hashed: str) -> bool:
    """Check a password against a stored hash.

    A password too long to hash cannot match a stored hash, so it is refused here
    instead of raising out of the login request.
    """
    try:
        encoded = _encode_password(password)
    except PasswordTooLongError:
        return False
    return bcrypt.checkpw(encoded, hashed.encode("utf-8"))

def create_access_token(data: dict, secret_key: str, algorithm: str = 'HS256', expires_delta: timedelta | None = None) -> str:
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.now(timezone.utc) + expires_delta
    else:
        expire = datetime.now(timezone.utc) + timedelta(minutes=30)
    to_encode.update({"exp": expire, "type": "access"})
    encoded_jwt = jwt.encode(to_encode, secret_key, algorithm=algorithm)
    return encoded_jwt

def create_refresh_token(data: dict, secret_key: str, algorithm: str = 'HS256', expires_delta: timedelta | None = None) -> str:
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.now(timezone.utc) + expires_delta
    else:
        expire = datetime.now(timezone.utc) + timedelta(days=7)
    to_encode.update({"exp": expire, "type": "refresh"})
    encoded_jwt = jwt.encode(to_encode, secret_key, algorithm=algorithm)
    return encoded_jwt

def decode_token(token: str, secret_key: str, algorithm: str = 'HS256') -> dict:
    try:
        payload = jwt.decode(token, secret_key, algorithms=[algorithm])
        return payload
    except jwt.InvalidTokenError:
        raise
