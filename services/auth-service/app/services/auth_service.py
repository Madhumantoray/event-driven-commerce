from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import delete, select, update
from datetime import datetime, timedelta
from app.models import User, RefreshToken
from shared.security import hash_password, verify_password, create_access_token, create_refresh_token, decode_token
from uuid import uuid4
import hashlib

async def register_user(db: AsyncSession, email: str, password: str, name: str) -> User:
    result = await db.execute(select(User).filter(User.email == email))
    if result.scalars().first():
        raise ValueError("Email already registered")

    user = User(
        email=email,
        password_hash=hash_password(password),
        name=name
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)
    return user

async def authenticate_user(db: AsyncSession, email: str, password: str) -> User | None:
    result = await db.execute(select(User).filter(User.email == email))
    user = result.scalars().first()
    if not user:
        return None
    if not user.is_active:
        # Deactivating an account has to stop it signing in, not only stop it
        # refreshing: the refresh path already rejects inactive users.
        return None
    if not verify_password(password, user.password_hash):
        return None
    return user

def _hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()

async def create_tokens(db: AsyncSession, user: User, settings) -> dict:
    access_token_expires = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(
        data={"sub": str(user.id), "role": user.role.value},
        secret_key=settings.JWT_SECRET_KEY,
        algorithm=settings.JWT_ALGORITHM,
        expires_delta=access_token_expires
    )

    refresh_token_expires = timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
    refresh_token = create_refresh_token(
        data={"sub": str(user.id)},
        secret_key=settings.JWT_SECRET_KEY,
        algorithm=settings.JWT_ALGORITHM,
        expires_delta=refresh_token_expires
    )

    token_hash = _hash_token(refresh_token)
    expires_at = datetime.utcnow() + refresh_token_expires

    db_refresh_token = RefreshToken(
        user_id=user.id,
        token_hash=token_hash,
        expires_at=expires_at
    )
    db.add(db_refresh_token)
    await db.commit()

    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "bearer"
    }

async def _revoke_all_tokens(db: AsyncSession, user_id) -> None:
    """Revoke every live refresh token a user holds."""
    await db.execute(
        update(RefreshToken)
        .where(RefreshToken.user_id == user_id, RefreshToken.is_revoked == False)
        .values(is_revoked=True)
    )
    await db.commit()

async def purge_expired_tokens(db: AsyncSession, now: datetime | None = None) -> int:
    """Delete refresh-token rows that can no longer be used for anything.

    Nothing ever removed a row from this table: every login and every refresh
    inserts one and they stayed for good, so it grew with the number of sign-ins
    rather than with the number of sessions that can still be used. An expired
    token cannot refresh anything (the refresh path refuses it before it can be
    rotated), so the only thing deleting it costs is the ability to call reuse on
    a token that is already dead.

    Revoked rows that have not expired stay: reuse detection needs them.
    """
    result = await db.execute(
        delete(RefreshToken).where(RefreshToken.expires_at <= (now or datetime.utcnow()))
    )
    await db.commit()
    return getattr(result, "rowcount", 0) or 0


async def refresh_access_token(db: AsyncSession, refresh_token: str, settings) -> dict:
    try:
        payload = decode_token(refresh_token, settings.JWT_SECRET_KEY, settings.JWT_ALGORITHM)
        user_id = payload.get("sub")
        if payload.get("type") != "refresh" or not user_id:
            raise ValueError("not a refresh token")
    except Exception:
        raise ValueError("Invalid refresh token")

    token_hash = _hash_token(refresh_token)
    # Look the row up without filtering on is_revoked or expiry: the two refusals
    # below are not the same event, and only one of them is suspicious.
    result = await db.execute(
        select(RefreshToken).filter(RefreshToken.token_hash == token_hash)
    )
    db_token = result.scalars().first()

    if not db_token:
        raise ValueError("Invalid or expired refresh token")

    if db_token.is_revoked:
        # A token that was already rotated away has come back. Either the old
        # token leaked or a client is replaying one, and in both cases this token
        # family can no longer be trusted: drop every live token for the user so
        # the thief and the legitimate holder both have to sign in again.
        await _revoke_all_tokens(db, user_id)
        raise ValueError("Refresh token has already been used")

    if db_token.expires_at <= datetime.utcnow():
        raise ValueError("Invalid or expired refresh token")

    user_result = await db.execute(select(User).filter(User.id == user_id))
    user = user_result.scalars().first()
    if not user or not user.is_active:
        raise ValueError("User not found or inactive")

    # Revoke old token
    db_token.is_revoked = True

    # Create new tokens
    tokens = await create_tokens(db, user, settings)
    return tokens

async def revoke_refresh_token(db: AsyncSession, refresh_token: str, settings) -> None:
    token_hash = _hash_token(refresh_token)
    result = await db.execute(select(RefreshToken).filter(RefreshToken.token_hash == token_hash))
    db_token = result.scalars().first()
    if db_token:
        db_token.is_revoked = True
        await db.commit()
