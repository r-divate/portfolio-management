import time

import httpx
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError, jwt

from app.core.config import settings

bearer = HTTPBearer(auto_error=False)


class AuthUser:
    def __init__(self, user_id: str) -> None:
        self.user_id = user_id


class _JwksCache:
    def __init__(self) -> None:
        self.expires_at: float = 0
        self.keys: list[dict] = []

    def get_valid_keys(self) -> list[dict] | None:
        if self.keys and time.time() < self.expires_at:
            return self.keys
        return None

    def update(self, keys: list[dict]) -> None:
        self.keys = keys
        self.expires_at = time.time() + settings.supabase_jwks_ttl_seconds


_jwks_cache = _JwksCache()


def _fetch_jwks_keys() -> list[dict]:
    cached = _jwks_cache.get_valid_keys()
    if cached is not None:
        return cached

    if not settings.supabase_url:
        return []

    jwks_url = f"{settings.supabase_url.rstrip('/')}/auth/v1/.well-known/jwks.json"
    response = httpx.get(jwks_url, timeout=10)
    response.raise_for_status()
    payload = response.json()
    keys = payload.get("keys", [])
    if not isinstance(keys, list):
        return []
    _jwks_cache.update(keys)
    return keys


def _resolve_signing_key(token: str) -> dict:
    unverified_header = jwt.get_unverified_header(token)
    kid = unverified_header.get("kid")
    alg = unverified_header.get("alg")
    if not kid or not alg:
        raise ValueError("Invalid token header")

    keys = _fetch_jwks_keys()
    for key in keys:
        if key.get("kid") == kid and key.get("alg") == alg:
            return key
    raise ValueError("Signing key not found")


async def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(bearer)) -> AuthUser:
    if credentials is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing token")

    if not settings.supabase_url:
        # Local fallback for early development.
        return AuthUser(user_id="dev-user")

    try:
        signing_key = _resolve_signing_key(credentials.credentials)
        payload = jwt.decode(
            credentials.credentials,
            signing_key,
            algorithms=["RS256", "ES256"],
            options={"verify_aud": False},
        )
        sub = payload.get("sub")
        if not sub:
            raise ValueError("missing sub")
        return AuthUser(user_id=sub)
    except (JWTError, ValueError, httpx.HTTPError) as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token") from exc
