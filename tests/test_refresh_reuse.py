"""Reuse of an already-rotated refresh token.

A refresh token that has been rotated away and then turns up again means the old
token leaked, or a client is replaying one. Before this, the request was simply
refused and the token that had replaced it stayed valid, so whoever held the old
copy was undetected and the account stayed open to them. Now the reuse revokes
every live token the user holds.

The fake session and the fixtures come from the auth-service tests next door.
"""

import pytest

from test_auth_service import (
    SETTINGS,
    FakeSession,
    auth_service,
    make_refresh_row,
    make_user,
)

pytestmark = pytest.mark.asyncio


async def test_a_reused_token_revokes_every_live_token_for_the_user():
    user = make_user()
    tokens = await auth_service.create_tokens(FakeSession(None), user, SETTINGS)
    already_rotated = make_refresh_row(tokens["refresh_token"], is_revoked=True)
    session = FakeSession(already_rotated)

    with pytest.raises(ValueError, match="already been used"):
        await auth_service.refresh_access_token(session, tokens["refresh_token"], SETTINGS)

    # The family revocation is a write, and it only counts once committed.
    assert session.commits == 1
    assert session.added == []


async def test_an_expired_token_is_not_treated_as_a_leak():
    """An ordinary expired token is a stale client, not evidence of theft."""
    user = make_user()
    tokens = await auth_service.create_tokens(FakeSession(None), user, SETTINGS)
    expired = make_refresh_row(tokens["refresh_token"], days_valid=-1)
    session = FakeSession(expired)

    with pytest.raises(ValueError, match="Invalid or expired refresh token"):
        await auth_service.refresh_access_token(session, tokens["refresh_token"], SETTINGS)

    assert session.commits == 0
