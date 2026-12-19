import jwt
from fastapi.concurrency import run_in_threadpool
from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import UnauthorizedError
from app.core.security import create_access_token, decode_token, hash_password, verify_password
from app.models.user import User, UserRole
from app.schemas.user import UserCreate

_DUMMY_HASH = hash_password("dummy-password-for-timing")

class EmailTakenError(Exception):
    pass

class RegistrationForbiddenError(Exception):
    pass

async def get_user_by_email(db: AsyncSession, email: str) -> User | None:
    return await db.scalar(select(User).where(User.email == email.lower()))

async def register_user(db: AsyncSession, data: UserCreate, actor: User | None) -> User:
    """The first account becomes OWNER. After that only an OWNER can add TEACHERs."""
    # Serialises registrations so two requests cannot both become the first OWNER.
    await db.execute(text("SELECT pg_advisory_xact_lock(1001)"))
    is_first = await db.scalar(select(func.count()).select_from(User)) == 0

    if not is_first and (actor is None or actor.role != UserRole.OWNER):
        raise RegistrationForbiddenError
    if await get_user_by_email(db, data.email):
        raise EmailTakenError

    user = User(
        email=data.email.lower(),
        hashed_password=await run_in_threadpool(hash_password, data.password),
        role=UserRole.OWNER if is_first else UserRole.TEACHER,
    )
    db.add(user)
    await db.commit()
    return user

async def authenticate_user(db: AsyncSession, email: str, password: str) -> User | None:
    user = await get_user_by_email(db, email)
    hashed = user.hashed_password if user else _DUMMY_HASH
    valid = await run_in_threadpool(verify_password, password, hashed)
    return user if valid else None

async def refresh_access_token(db: AsyncSession, refresh_token: str) -> str:
    try:
        user_id = int(decode_token(refresh_token, "refresh")["sub"])
    except (jwt.InvalidTokenError, ValueError):
        raise UnauthorizedError("Invalid or expired refresh token")
    user = await db.get(User, user_id)
    if user is None:
        raise UnauthorizedError("Invalid or expired refresh token")
    return create_access_token(str(user.id))
