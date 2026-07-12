from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_db
from app.models import User
from fastapi import Depends

DEV_USER_EMAIL = "dev@local"


async def get_current_user(db: AsyncSession = Depends(get_db)) -> User:
    """Development mode: auto-provision a single local user (no sign-in required)."""
    result = await db.execute(select(User).where(User.email == DEV_USER_EMAIL))
    user = result.scalar_one_or_none()
    if not user:
        user = User(email=DEV_USER_EMAIL, name="Developer")
        db.add(user)
        await db.commit()
        await db.refresh(user)
    return user
