"""Tests for the auth service: registration, login, tokens and refresh rotation.

The database session is a small fake, so these run without Postgres and without
the network. They cover the rules the service applies (who may sign in, what is
stored, how a refresh token is rotated), which had no tests before.
"""

import hashlib
import importlib
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest

from shared.security import decode_token, hash_password, verify_password

ROOT = Path(__file__).resolve().parents[1]
AUTH_SERVICE_DIR = ROOT / "services" / "auth-service"


def _import_auth_service():
    """Import the auth service's modules without leaving `app` in sys.modules.

    Every service here names its package `app`, and the other test modules import
    theirs (test_payment_logic.py imports app.consumers), so whoever imports
    first owns sys.modules["app"]. Load ours, keep the objects we need, then hand
    the name back so the other tests are unaffected.
    """
    services_dir = str(ROOT / "services")
    if services_dir not in sys.path:
        sys.path.insert(0, services_dir)
    sys.path.insert(0, str(AUTH_SERVICE_DIR))
    try:
        models = importlib.import_module("app.models")
        service = importlib.import_module("app.services.auth_service")
    finally:
        sys.path.remove(str(AUTH_SERVICE_DIR))
        for name in [n for n in list(sys.modules) if n == "app" or n.startswith("app.")]:
            del sys.modules[name]
    return models, service


_models, auth_service = _import_auth_service()
RefreshToken = _models.RefreshToken
UserRole = _models.UserRole

PASSWORD = "CorrectHorse1"
USER_ID = "11111111-1111-1111-1111-111111111111"

SETTINGS = SimpleNamespace(
    JWT_SECRET_KEY="test-secret",
    JWT_ALGORITHM="HS256",
    ACCESS_TOKEN_EXPIRE_MINUTES=30,
    REFRESH_TOKEN_EXPIRE_DAYS=7,
)


class FakeResult:
    def __init__(self, value):
        self._value = value

    def scalars(self):
        return self

    def first(self):
        return self._value


class FakeSession:
    """Just enough of AsyncSession for the service functions.

    Each call to execute() returns the next queued value, so a test states the
    rows it expects the service to look up, in order.
    """

    def __init__(self, *results):
        self._results = list(results)
        self.added = []
        self.commits = 0

    async def execute(self, statement):
        return FakeResult(self._results.pop(0) if self._results else None)

    def add(self, obj):
        self.added.append(obj)

    async def commit(self):
        self.commits += 1

    async def refresh(self, obj):
        pass


def make_user(email="user@example.com", password=PASSWORD, is_active=True):
    return SimpleNamespace(
        id=USER_ID,
        email=email,
        name="Test User",
        password_hash=hash_password(password),
        is_active=is_active,
        role=UserRole.USER,
    )


def make_refresh_row(token, is_revoked=False, days_valid=7):
    return SimpleNamespace(
        user_id=USER_ID,
        token_hash=hashlib.sha256(token.encode()).hexdigest(),
        expires_at=datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(days=days_valid),
        is_revoked=is_revoked,
    )


# --------------------------------------------------------------------------- #
# Registration
# --------------------------------------------------------------------------- #


@pytest.mark.asyncio
async def test_register_rejects_an_email_that_is_already_taken():
    session = FakeSession(make_user())

    with pytest.raises(ValueError, match="already registered"):
        await auth_service.register_user(session, "user@example.com", PASSWORD, "Test User")

    assert session.added == []


@pytest.mark.asyncio
async def test_register_stores_a_hash_and_never_the_password():
    session = FakeSession(None)

    user = await auth_service.register_user(session, "new@example.com", PASSWORD, "New User")

    assert session.added == [user]
    assert user.password_hash != PASSWORD
    assert verify_password(PASSWORD, user.password_hash)


# --------------------------------------------------------------------------- #
# Login
# --------------------------------------------------------------------------- #


@pytest.mark.asyncio
async def test_login_accepts_the_right_password():
    user = make_user()
    assert await auth_service.authenticate_user(FakeSession(user), user.email, PASSWORD) is user


@pytest.mark.asyncio
async def test_login_rejects_a_wrong_password():
    user = make_user()
    assert await auth_service.authenticate_user(FakeSession(user), user.email, "WrongPassword1") is None


@pytest.mark.asyncio
async def test_login_rejects_an_unknown_email():
    assert await auth_service.authenticate_user(FakeSession(None), "nobody@example.com", PASSWORD) is None


@pytest.mark.asyncio
async def test_login_rejects_a_deactivated_account():
    """A deactivated user must not be able to sign in again."""
    user = make_user(is_active=False)
    assert await auth_service.authenticate_user(FakeSession(user), user.email, PASSWORD) is None


# --------------------------------------------------------------------------- #
# Issuing tokens
# --------------------------------------------------------------------------- #


@pytest.mark.asyncio
async def test_create_tokens_returns_an_access_and_refresh_pair():
    session = FakeSession()

    tokens = await auth_service.create_tokens(session, make_user(), SETTINGS)

    access = decode_token(tokens["access_token"], SETTINGS.JWT_SECRET_KEY)
    refresh = decode_token(tokens["refresh_token"], SETTINGS.JWT_SECRET_KEY)
    assert access["sub"] == USER_ID and access["type"] == "access"
    assert refresh["sub"] == USER_ID and refresh["type"] == "refresh"
    assert tokens["token_type"] == "bearer"


@pytest.mark.asyncio
async def test_create_tokens_stores_only_a_hash_of_the_refresh_token():
    session = FakeSession()

    tokens = await auth_service.create_tokens(session, make_user(), SETTINGS)

    stored = [obj for obj in session.added if isinstance(obj, RefreshToken)]
    assert len(stored) == 1
    assert stored[0].token_hash == hashlib.sha256(tokens["refresh_token"].encode()).hexdigest()
    assert tokens["refresh_token"] not in stored[0].token_hash


# --------------------------------------------------------------------------- #
# Refreshing
# --------------------------------------------------------------------------- #


@pytest.mark.asyncio
async def test_refresh_revokes_the_old_row_and_stores_a_new_one():
    user = make_user()
    session = FakeSession(None)
    tokens = await auth_service.create_tokens(session, user, SETTINGS)
    refresh_token = tokens["refresh_token"]

    row = make_refresh_row(refresh_token)
    session = FakeSession(row, user)

    new_tokens = await auth_service.refresh_access_token(session, refresh_token, SETTINGS)

    assert row.is_revoked is True
    stored = [obj for obj in session.added if isinstance(obj, RefreshToken)]
    assert len(stored) == 1
    assert stored[0].token_hash == hashlib.sha256(new_tokens["refresh_token"].encode()).hexdigest()
    assert decode_token(new_tokens["access_token"], SETTINGS.JWT_SECRET_KEY)["type"] == "access"


@pytest.mark.asyncio
async def test_refresh_rejects_a_valid_token_that_is_not_stored():
    """A correctly signed refresh token that was never issued (or was revoked) is refused."""
    from shared.security import create_refresh_token

    never_issued = create_refresh_token({"sub": USER_ID}, SETTINGS.JWT_SECRET_KEY)

    with pytest.raises(ValueError, match="Invalid or expired refresh token"):
        await auth_service.refresh_access_token(FakeSession(None), never_issued, SETTINGS)


@pytest.mark.asyncio
async def test_refresh_rejects_a_token_that_is_not_a_jwt():
    with pytest.raises(ValueError, match="Invalid refresh token"):
        await auth_service.refresh_access_token(FakeSession(), "not-a-real-token", SETTINGS)


@pytest.mark.asyncio
async def test_refresh_rejects_a_token_signed_with_another_key():
    from shared.security import create_refresh_token

    foreign = create_refresh_token({"sub": USER_ID}, "another-secret")

    with pytest.raises(ValueError, match="Invalid refresh token"):
        await auth_service.refresh_access_token(FakeSession(), foreign, SETTINGS)


@pytest.mark.asyncio
async def test_refresh_rejects_a_deactivated_user():
    user = make_user(is_active=False)
    session = FakeSession(None)
    tokens = await auth_service.create_tokens(session, make_user(), SETTINGS)
    row = make_refresh_row(tokens["refresh_token"])

    with pytest.raises(ValueError, match="inactive"):
        await auth_service.refresh_access_token(FakeSession(row, user), tokens["refresh_token"], SETTINGS)


# --------------------------------------------------------------------------- #
# Logout
# --------------------------------------------------------------------------- #


@pytest.mark.asyncio
async def test_logout_revokes_the_stored_token():
    row = make_refresh_row("some-refresh-token")
    session = FakeSession(row)

    await auth_service.revoke_refresh_token(session, "some-refresh-token", SETTINGS)

    assert row.is_revoked is True
    assert session.commits == 1


@pytest.mark.asyncio
async def test_logout_of_an_unknown_token_is_a_no_op():
    session = FakeSession(None)

    await auth_service.revoke_refresh_token(session, "unknown-token", SETTINGS)

    assert session.commits == 0
