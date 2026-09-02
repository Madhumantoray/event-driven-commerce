from dataclasses import dataclass

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from shared.security import decode_token

security = HTTPBearer()


@dataclass
class TokenUser:
    user_id: str
    role: str
    token_type: str = "access"


def get_token_user_factory(secret_key: str, algorithm: str = "HS256"):
    async def get_token_user(
        credentials: HTTPAuthorizationCredentials = Depends(security),
    ) -> TokenUser:
        try:
            payload = decode_token(credentials.credentials, secret_key, algorithm)
        except Exception:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Could not validate credentials",
                headers={"WWW-Authenticate": "Bearer"},
            )
        user_id = payload.get("sub")
        if not user_id or payload.get("type") != "access":
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")
        return TokenUser(user_id=user_id, role=payload.get("role", "user"))

    return get_token_user


def require_admin_factory(get_token_user):
    async def require_admin(user: TokenUser = Depends(get_token_user)) -> TokenUser:
        if user.role != "admin":
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Admin privileges required")
        return user

    return require_admin
