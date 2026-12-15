import os
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pwdlib import PasswordHash
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_db
from app.models.driver import Driver, DriverSession

TOKEN_TTL = timedelta(minutes=20)
TOKEN_ISSUER = "cruza-api"
TOKEN_AUDIENCE = "cruza-driver"
TOKEN_SECRET_ENV = "CRUZA_DRIVER_TOKEN_SECRET"

password_hasher = PasswordHash.recommended()
_DUMMY_PASSWORD_HASH = password_hasher.hash(
    "unusable-driver-authentication-timing-value"
)
_bearer = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class AuthenticatedDriver:
    driver: Driver
    session: DriverSession


def _token_secret() -> str:
    secret = os.environ.get(
        TOKEN_SECRET_ENV, settings.cruza_driver_token_secret.get_secret_value()
    )
    if len(secret.encode("utf-8")) < 32:
        raise HTTPException(503, "Firma de sesión no configurada")
    return secret


def hash_password(password: str) -> str:
    return password_hasher.hash(password)


def verify_password(password: str, encoded_hash: str | None) -> bool:
    try:
        return (
            password_hasher.verify(password, encoded_hash or _DUMMY_PASSWORD_HASH)
            and encoded_hash is not None
        )
    except Exception:
        return False


def create_access_token(
    driver_id: uuid.UUID, jti: uuid.UUID, issued_at: datetime
) -> str:
    expires_at = issued_at + TOKEN_TTL
    return jwt.encode(
        {
            "sub": str(driver_id),
            "jti": str(jti),
            "role": "DRIVER",
            "iat": issued_at,
            "exp": expires_at,
            "iss": TOKEN_ISSUER,
            "aud": TOKEN_AUDIENCE,
        },
        _token_secret(),
        algorithm="HS256",
    )


async def get_current_driver(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    db: AsyncSession = Depends(get_db),
) -> AuthenticatedDriver:
    unauthorized = HTTPException(
        status_code=401,
        detail="Invalid or expired driver credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise unauthorized

    try:
        claims = jwt.decode(
            credentials.credentials,
            _token_secret(),
            algorithms=["HS256"],
            audience=TOKEN_AUDIENCE,
            issuer=TOKEN_ISSUER,
            options={"require": ["sub", "jti", "role", "iat", "exp", "iss", "aud"]},
        )
        if claims["role"] != "DRIVER":
            raise unauthorized
        driver_id = uuid.UUID(claims["sub"])
        jti = uuid.UUID(claims["jti"])
    except (jwt.PyJWTError, KeyError, TypeError, ValueError):
        raise unauthorized

    session = await db.scalar(
        select(DriverSession).where(
            DriverSession.jti == jti,
            DriverSession.driver_id == driver_id,
            DriverSession.revoked_at.is_(None),
            DriverSession.expires_at > datetime.now(timezone.utc),
        )
    )
    if session is None:
        raise unauthorized

    driver = await db.get(Driver, driver_id)
    if driver is None or not driver.is_active or driver.role != "DRIVER":
        raise unauthorized
    return AuthenticatedDriver(driver=driver, session=session)
