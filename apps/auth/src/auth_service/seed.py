import asyncio
import sys

from nezanyato_common.db import create_engine, create_session_factory
from nezanyato_common.security import Role
from sqlalchemy import select

from auth_service.config import Settings
from auth_service.models import User
from auth_service.service import create_user_as_admin


async def seed_admin(settings: Settings) -> str:
    if settings.seed_admin_email is None or settings.seed_admin_password is None:
        raise RuntimeError("SEED_ADMIN_EMAIL and SEED_ADMIN_PASSWORD must be set")

    email = str(settings.seed_admin_email).strip().lower()
    engine = create_engine(str(settings.database_url))
    session_factory = create_session_factory(engine)
    try:
        async with session_factory() as session:
            existing = await session.scalar(select(User).where(User.email == email))
            if existing is not None:
                return f"Admin account {email} already exists"
            await create_user_as_admin(
                session,
                settings,
                email=email,
                password=settings.seed_admin_password.get_secret_value(),
                full_name="System Administrator",
                role=Role.ADMIN,
            )
            return f"Created admin account {email}"
    finally:
        await engine.dispose()


def main() -> None:
    settings = Settings()
    try:
        message = asyncio.run(seed_admin(settings))
    except RuntimeError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc
    print(message)
