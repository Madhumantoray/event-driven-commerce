"""Expired refresh tokens are deleted, and only the expired ones.

Nothing ever removed a row from refresh_tokens: each login and each refresh
inserted one and they stayed for good, so the table grew with the number of
sign-ins. The sweep deletes the rows that have expired, because an expired token
cannot refresh anything, and leaves the revoked-but-live ones where reuse
detection can still find them.

The fake session comes from the auth-service tests next door.
"""

from datetime import datetime
from types import SimpleNamespace

import pytest

from test_auth_service import auth_service

pytestmark = pytest.mark.asyncio


class RecordingSession:
    """Just enough of AsyncSession to see the statement the sweep sends."""

    def __init__(self, rowcount=0):
        self.statements = []
        self.commits = 0
        self.rowcount = rowcount

    async def execute(self, statement):
        self.statements.append(statement)
        return SimpleNamespace(rowcount=self.rowcount)

    async def commit(self):
        self.commits += 1


async def test_the_sweep_deletes_expired_rows_and_commits():
    session = RecordingSession(rowcount=4)

    removed = await auth_service.purge_expired_tokens(session)

    assert removed == 4
    assert session.commits == 1
    assert len(session.statements) == 1
    statement = str(session.statements[0])
    assert statement.startswith("DELETE FROM refresh_tokens")
    assert "expires_at <=" in statement


async def test_the_sweep_leaves_revoked_rows_for_reuse_detection():
    session = RecordingSession()

    await auth_service.purge_expired_tokens(session)

    # A revoked token that has not expired is the evidence that a replay is a
    # replay, so the delete must not reach it.
    assert "is_revoked" not in str(session.statements[0])


async def test_the_sweep_uses_the_time_it_is_given():
    session = RecordingSession()
    moment = datetime(2026, 1, 1, 12, 0, 0)

    await auth_service.purge_expired_tokens(session, now=moment)

    assert session.statements[0].compile().params["expires_at_1"] == moment


async def test_a_sweep_that_finds_nothing_still_commits():
    session = RecordingSession(rowcount=0)

    assert await auth_service.purge_expired_tokens(session) == 0
    assert session.commits == 1
