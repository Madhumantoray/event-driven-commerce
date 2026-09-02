from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession
from app.schemas import UserRegisterRequest, UserLoginRequest, TokenResponse, RefreshTokenRequest, UserResponse, MessageResponse
from app.dependencies import get_db, get_current_user
from app.services import auth_service
from app.config import settings
from shared.redis_client import enforce_rate_limit

router = APIRouter(prefix="/auth", tags=["Authentication"])

@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
async def register(request: UserRegisterRequest, db: AsyncSession = Depends(get_db)):
    try:
        user = await auth_service.register_user(db, request.email, request.password, request.name)
        return {
            "id": str(user.id),
            "email": user.email,
            "name": user.name,
            "role": user.role,
            "is_active": user.is_active,
            "created_at": user.created_at,
        }
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

@router.post("/login", response_model=TokenResponse)
async def login(request: UserLoginRequest, http_request: Request, db: AsyncSession = Depends(get_db)):
    await enforce_rate_limit(
        http_request,
        getattr(http_request.app.state, "redis", None),
        "login",
        limit=settings.LOGIN_RATE_LIMIT,
    )
    user = await auth_service.authenticate_user(db, request.email, request.password)
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")
    
    tokens = await auth_service.create_tokens(db, user, settings)
    return tokens

@router.post("/refresh", response_model=TokenResponse)
async def refresh(request: RefreshTokenRequest, db: AsyncSession = Depends(get_db)):
    try:
        tokens = await auth_service.refresh_access_token(db, request.refresh_token, settings)
        return tokens
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(e))

@router.post("/logout", response_model=MessageResponse)
async def logout(request: RefreshTokenRequest, db: AsyncSession = Depends(get_db), current_user = Depends(get_current_user)):
    await auth_service.revoke_refresh_token(db, request.refresh_token, settings)
    return {"message": "Successfully logged out"}
