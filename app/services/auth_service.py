"""Authentication and user account services."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import create_access_token, hash_password, verify_password
from app.db.models import User
from app.logger import logger


class AuthError(Exception):
    """Base auth service error."""


class EmailAlreadyRegisteredError(AuthError):
    pass


class InvalidCredentialsError(AuthError):
    pass


class InactiveUserError(AuthError):
    pass


def register_user(
    db: Session,
    *,
    email: str,
    password: str,
    full_name: str | None = None,
) -> User:
    existing = db.scalar(select(User).where(User.email == email.lower().strip()))
    if existing:
        raise EmailAlreadyRegisteredError("Email is already registered")

    user = User(
        email=email.lower().strip(),
        password_hash=hash_password(password),
        full_name=full_name,
        is_active=True,
        is_superuser=False,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    logger.info("Registered user id=%s", user.id)
    return user


def authenticate_user(db: Session, *, email: str, password: str) -> User:
    user = db.scalar(select(User).where(User.email == email.lower().strip()))
    if user is None or not verify_password(user.password_hash, password):
        raise InvalidCredentialsError("Invalid email or password")
    if not user.is_active:
        raise InactiveUserError("User account is deactivated")
    return user


def issue_access_token(user: User) -> str:
    return create_access_token(
        user.id,
        extra_claims={
            "email": user.email,
            "is_superuser": bool(user.is_superuser),
            "role": "super_admin" if user.is_superuser else "developer",
        },
    )


def set_user_active(db: Session, user: User, *, is_active: bool) -> User:
    user.is_active = is_active
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def create_super_admin(
    db: Session,
    *,
    email: str,
    password: str,
    full_name: str | None = None,
) -> User:
    """
    Bootstrap a Super Admin account.
    Intended for CLI use only — never exposed via public registration.
    """
    existing = db.scalar(select(User).where(User.email == email.lower().strip()))
    if existing:
        if existing.is_superuser:
            raise EmailAlreadyRegisteredError("Super Admin with this email already exists")
        existing.password_hash = hash_password(password)
        existing.full_name = full_name or existing.full_name
        existing.is_superuser = True
        existing.is_active = True
        db.add(existing)
        db.commit()
        db.refresh(existing)
        logger.info("Promoted user id=%s to Super Admin", existing.id)
        return existing

    user = User(
        email=email.lower().strip(),
        password_hash=hash_password(password),
        full_name=full_name,
        is_active=True,
        is_superuser=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    logger.info("Created Super Admin user id=%s", user.id)
    return user
