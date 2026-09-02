from fastapi import Request
from sqlalchemy.ext.asyncio import AsyncSession
from typing import AsyncGenerator

from app.config import settings
from shared.jwt_auth import get_token_user_factory, require_admin_factory

get_current_user = get_token_user_factory(settings.JWT_SECRET_KEY, settings.JWT_ALGORITHM)
require_admin = require_admin_factory(get_current_user)


async def get_db(request: Request) -> AsyncGenerator[AsyncSession, None]:
    async with request.app.state.session_factory() as session:
        yield session
