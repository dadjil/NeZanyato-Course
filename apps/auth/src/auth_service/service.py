import hashlib
import secrets
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from nezanyato_common.kafka.events import TOPIC_USER_EVENTS, EventEnvelope, EventType
from nezanyato_common.kafka.outbox import enqueue_event
from nezanyato_common.logging import get_logger
from nezanyato_common.security import Role, create_access_token, generate_csrf_token
from nezanyato_common.web.errors import (
    ConflictError,
    ForbiddenError,
    NotFoundError,
    UnauthorizedError,
)
from sqlalchemy import func, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from auth_service.config import Settings
from auth_service.models import RefreshSession, User
from auth_service.passwords import hash_password, verify_dummy_password, verify_password

logger = get_logger(__name__)

REFRESH_TOKEN_BYTES = 48


@dataclass(frozen=True)
class IssuedTokens:
    access_token: str
    refresh_token: str
    csrf_token: str
    refresh_session_id: uuid.UUID


@dataclass(frozen=True)
class AuthResult:
    user: User
    tokens: IssuedTokens


def hash_refresh_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def _as_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


async def commit_or_conflict(session: AsyncSession) -> None:
    try:
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise ConflictError(
            "Email is already registered",
            code="email_taken",
        ) from exc


async def create_user_record(
    session: AsyncSession,
    *,
    email: str,
    password: str,
    full_name: str,
    role: Role,
) -> User:
    normalized_email = email.strip().lower()
    existing_id = await session.scalar(select(User.id).where(User.email == normalized_email))
    if existing_id is not None:
        raise ConflictError("Email is already registered", code="email_taken")

    user = User(
        email=normalized_email,
        full_name=full_name.strip(),
        hashed_password=await hash_password(password),
        role=role,
    )
    session.add(user)
    await session.flush()
    return user


async def issue_tokens(
    session: AsyncSession,
    settings: Settings,
    user: User,
    *,
    family_id: uuid.UUID | None = None,
    user_agent: str | None = None,
    ip_address: str | None = None,
) -> IssuedTokens:
    access_token, _ = create_access_token(
        user_id=user.id,
        role=user.role,
        secret=settings.jwt_secret.get_secret_value(),
        issuer=settings.jwt_issuer,
        ttl_seconds=settings.access_token_ttl_seconds,
    )
    raw_refresh_token = secrets.token_urlsafe(REFRESH_TOKEN_BYTES)
    refresh_session = RefreshSession(
        user_id=user.id,
        family_id=family_id or uuid.uuid4(),
        token_hash=hash_refresh_token(raw_refresh_token),
        expires_at=datetime.now(UTC) + timedelta(days=settings.refresh_token_ttl_days),
        user_agent=user_agent[:512] if user_agent else None,
        ip_address=ip_address,
    )
    session.add(refresh_session)
    await session.flush()
    return IssuedTokens(
        access_token=access_token,
        refresh_token=raw_refresh_token,
        csrf_token=generate_csrf_token(),
        refresh_session_id=refresh_session.id,
    )


def _enqueue_user_event(
    session: AsyncSession,
    settings: Settings,
    event_type: EventType,
    *,
    user: User,
    extra: dict[str, object] | None = None,
) -> None:
    payload: dict[str, object] = {
        "user_id": str(user.id),
        "email": user.email,
        "full_name": user.full_name,
        "role": user.role.value,
    }
    if extra:
        payload.update(extra)
    enqueue_event(
        session,
        topic=TOPIC_USER_EVENTS,
        key=str(user.id),
        event=EventEnvelope(
            event_type=event_type,
            producer=settings.service_name,
            payload=payload,
        ),
    )


async def register_user(
    session: AsyncSession,
    settings: Settings,
    *,
    email: str,
    password: str,
    full_name: str,
    user_agent: str | None,
    ip_address: str | None,
) -> AuthResult:
    user = await create_user_record(
        session,
        email=email,
        password=password,
        full_name=full_name,
        role=Role.STUDENT,
    )
    tokens = await issue_tokens(
        session,
        settings,
        user,
        user_agent=user_agent,
        ip_address=ip_address,
    )
    _enqueue_user_event(session, settings, EventType.USER_REGISTERED, user=user)
    await commit_or_conflict(session)
    logger.info("user_registered", user_id=str(user.id), role=user.role.value)
    return AuthResult(user=user, tokens=tokens)


async def create_user_as_admin(
    session: AsyncSession,
    settings: Settings,
    *,
    email: str,
    password: str,
    full_name: str,
    role: Role,
) -> User:
    user = await create_user_record(
        session,
        email=email,
        password=password,
        full_name=full_name,
        role=role,
    )
    _enqueue_user_event(session, settings, EventType.USER_REGISTERED, user=user)
    await commit_or_conflict(session)
    logger.info("user_created_by_admin", user_id=str(user.id), role=user.role.value)
    return user


async def login_user(
    session: AsyncSession,
    settings: Settings,
    *,
    email: str,
    password: str,
    user_agent: str | None,
    ip_address: str | None,
) -> AuthResult:
    normalized_email = email.strip().lower()
    user = await session.scalar(select(User).where(User.email == normalized_email))
    if user is None:
        await verify_dummy_password(password)
        logger.info("login_failed", reason="unknown_email", ip_address=ip_address)
        raise UnauthorizedError("Invalid email or password", code="invalid_credentials")
    if not await verify_password(password, user.hashed_password):
        logger.info(
            "login_failed", reason="bad_password", user_id=str(user.id), ip_address=ip_address
        )
        raise UnauthorizedError("Invalid email or password", code="invalid_credentials")
    if not user.is_active:
        logger.info(
            "login_failed", reason="disabled_account", user_id=str(user.id), ip_address=ip_address
        )
        raise ForbiddenError("Account is disabled", code="account_disabled")

    user.last_login_at = datetime.now(UTC)
    tokens = await issue_tokens(
        session,
        settings,
        user,
        user_agent=user_agent,
        ip_address=ip_address,
    )
    await session.commit()
    logger.info("login_succeeded", user_id=str(user.id), ip_address=ip_address)
    return AuthResult(user=user, tokens=tokens)


async def _revoke_family(
    session: AsyncSession,
    family_id: uuid.UUID,
    revoked_at: datetime,
) -> None:
    await session.execute(
        update(RefreshSession)
        .where(
            RefreshSession.family_id == family_id,
            RefreshSession.revoked_at.is_(None),
        )
        .values(revoked_at=revoked_at)
    )


async def rotate_refresh_token(
    session: AsyncSession,
    settings: Settings,
    *,
    raw_token: str,
    user_agent: str | None,
    ip_address: str | None,
) -> AuthResult:
    token_hash = hash_refresh_token(raw_token)
    refresh_session = await session.scalar(
        select(RefreshSession).where(RefreshSession.token_hash == token_hash).with_for_update(),
    )
    if refresh_session is None:
        logger.info("refresh_failed", reason="unknown_token", ip_address=ip_address)
        raise UnauthorizedError("Invalid refresh token", code="invalid_refresh_token")

    now = datetime.now(UTC)
    if refresh_session.revoked_at is not None:
        await _revoke_family(session, refresh_session.family_id, now)
        await session.commit()
        logger.warning(
            "refresh_token_reuse_detected",
            user_id=str(refresh_session.user_id),
            family_id=str(refresh_session.family_id),
            ip_address=ip_address,
        )
        raise UnauthorizedError("Refresh token reuse detected", code="refresh_token_reuse")

    if _as_utc(refresh_session.expires_at) <= now:
        refresh_session.revoked_at = now
        await session.commit()
        logger.info("refresh_failed", reason="expired", user_id=str(refresh_session.user_id))
        raise UnauthorizedError("Refresh token has expired", code="refresh_token_expired")

    user = await session.get(User, refresh_session.user_id)
    if user is None or not user.is_active:
        await _revoke_family(session, refresh_session.family_id, now)
        await session.commit()
        logger.info(
            "refresh_failed", reason="account_unavailable", user_id=str(refresh_session.user_id)
        )
        raise UnauthorizedError("Account is not available", code="account_unavailable")

    refresh_session.revoked_at = now
    tokens = await issue_tokens(
        session,
        settings,
        user,
        family_id=refresh_session.family_id,
        user_agent=user_agent,
        ip_address=ip_address,
    )
    refresh_session.replaced_by_id = tokens.refresh_session_id
    await session.commit()
    logger.info("refresh_succeeded", user_id=str(user.id), ip_address=ip_address)
    return AuthResult(user=user, tokens=tokens)


async def revoke_refresh_token(
    session: AsyncSession,
    *,
    raw_token: str,
    all_devices: bool,
) -> None:
    token_hash = hash_refresh_token(raw_token)
    refresh_session = await session.scalar(
        select(RefreshSession).where(RefreshSession.token_hash == token_hash).with_for_update(),
    )
    if refresh_session is None:
        return

    now = datetime.now(UTC)
    if all_devices:
        await _revoke_family(session, refresh_session.family_id, now)
    elif refresh_session.revoked_at is None:
        refresh_session.revoked_at = now
    await session.commit()


async def get_user(session: AsyncSession, user_id: uuid.UUID) -> User:
    user = await session.get(User, user_id)
    if user is None:
        raise NotFoundError("User not found", code="user_not_found")
    return user


async def list_users(
    session: AsyncSession,
    *,
    query: str | None,
    role: Role | None,
    limit: int,
    offset: int,
) -> tuple[list[User], int]:
    conditions = []
    if query:
        pattern = f"%{query.strip()}%"
        conditions.append(
            or_(User.email.ilike(pattern), User.full_name.ilike(pattern)),
        )
    if role is not None:
        conditions.append(User.role == role)

    total = await session.scalar(select(func.count()).select_from(User).where(*conditions))
    statement = (
        select(User)
        .where(*conditions)
        .order_by(User.created_at.desc(), User.id)
        .limit(limit)
        .offset(offset)
    )
    users = list((await session.scalars(statement)).all())
    return users, int(total or 0)


async def update_user(
    session: AsyncSession,
    settings: Settings,
    *,
    actor_id: uuid.UUID,
    user_id: uuid.UUID,
    role: Role | None,
    is_active: bool | None,
) -> User:
    user = await get_user(session, user_id)

    if user.id == actor_id:
        demoting_self = role is not None and role != Role.ADMIN
        disabling_self = is_active is False
        if demoting_self or disabling_self:
            raise ConflictError(
                "You cannot change your own role or disable your own account",
                code="self_update_forbidden",
            )

    previous_role = user.role
    role_changed = role is not None and role != previous_role
    active_changed = is_active is not None and is_active != user.is_active

    if role is not None:
        user.role = role
    if is_active is not None:
        user.is_active = is_active

    if role_changed:
        _enqueue_user_event(
            session,
            settings,
            EventType.USER_ROLE_CHANGED,
            user=user,
            extra={"previous_role": previous_role.value},
        )
    if active_changed and is_active is False:
        _enqueue_user_event(session, settings, EventType.USER_DEACTIVATED, user=user)
    if active_changed and is_active is True:
        _enqueue_user_event(session, settings, EventType.USER_ACTIVATED, user=user)

    await session.commit()
    logger.info(
        "user_updated",
        user_id=str(user.id),
        role_changed=role_changed,
        active_changed=active_changed,
        actor_id=str(actor_id),
    )
    return user
