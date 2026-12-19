from fastapi import APIRouter, HTTPException, status

from app.api.deps import DbSession, OptionalUser
from app.core.security import create_access_token, create_refresh_token
from app.models.user import User
from app.schemas.user import AccessToken, LoginRequest, RefreshRequest, TokenPair, UserCreate, UserRead
from app.services import auth as auth_service

router = APIRouter()

@router.post("/register", response_model=UserRead, status_code=status.HTTP_201_CREATED)
async def register(data: UserCreate, db: DbSession, actor: OptionalUser) -> User:
    try:
        return await auth_service.register_user(db, data, actor)
    except auth_service.RegistrationForbiddenError:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Only an OWNER can register users")
    except auth_service.EmailTakenError:
        raise HTTPException(status.HTTP_409_CONFLICT, "Email already registered")

@router.post("/login", response_model=TokenPair)
async def login(data: LoginRequest, db: DbSession) -> TokenPair:
    user = await auth_service.authenticate_user(db, data.email, data.password)
    if user is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Incorrect email or password")
    subject = str(user.id)
    return TokenPair(
        access_token=create_access_token(subject),
        refresh_token=create_refresh_token(subject),
    )

@router.post("/refresh", response_model=AccessToken)
async def refresh(data: RefreshRequest, db: DbSession) -> AccessToken:
    token = await auth_service.refresh_access_token(db, data.refresh_token)
    return AccessToken(access_token=token)
