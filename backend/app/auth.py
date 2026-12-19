import json
import time
import urllib.request
from dataclasses import dataclass, field

import jwt

from .config import Settings
from .errors import ApiError


@dataclass(frozen=True)
class Principal:
    user_id: str
    email: str | None = None
    role: str = "user"
    claims: dict = field(default_factory=dict)


_jwks_cache: dict[str, tuple[float, dict]] = {}
_JWKS_TTL = 3600


def clear_jwks_cache() -> None:
    _jwks_cache.clear()


def _fetch_jwks(settings: Settings) -> dict:
    if settings.jwks_json:
        try:
            return json.loads(settings.jwks_json)
        except Exception as exc:
            raise ApiError(503, "Auth configuration error") from exc
    cached = _jwks_cache.get(settings.jwks_url)
    now = time.time()
    if cached and cached[0] > now:
        return cached[1]
    try:
        with urllib.request.urlopen(settings.jwks_url, timeout=5) as resp:
            data = json.loads(resp.read().decode())
    except Exception as exc:
        if cached:
            return cached[1]
        raise ApiError(503, "Authentication provider unavailable") from exc
    _jwks_cache[settings.jwks_url] = (now + _JWKS_TTL, data)
    return data


def _find_key(jwks: dict, kid: str | None) -> dict | None:
    keys = jwks.get("keys", [])
    if kid:
        for key in keys:
            if key.get("kid") == kid:
                return key
    return keys[0] if len(keys) == 1 else None


def verify_token(token: str, settings: Settings) -> Principal:
    try:
        header = jwt.get_unverified_header(token)
    except jwt.InvalidTokenError as exc:
        raise ApiError(401, "Invalid token") from exc
    if header.get("alg") not in {"RS256", "ES256"}:
        raise ApiError(401, "Invalid token algorithm")
    jwks = _fetch_jwks(settings)
    key_data = _find_key(jwks, header.get("kid"))
    if key_data is None:
        _jwks_cache.pop(settings.jwks_url, None)
        jwks = _fetch_jwks(settings)
        key_data = _find_key(jwks, header.get("kid"))
    if key_data is None:
        raise ApiError(401, "Signing key not found")
    try:
        jwk = jwt.PyJWK.from_dict(key_data)
        claims = jwt.decode(
            token,
            jwk.key,
            algorithms=[header.get("alg")],
            audience=settings.supabase_jwt_aud,
            issuer=settings.jwt_issuer,
            options={"require": ["exp", "sub"]},
        )
    except jwt.ExpiredSignatureError as exc:
        raise ApiError(401, "Token expired") from exc
    except jwt.InvalidTokenError as exc:
        raise ApiError(401, "Invalid token") from exc
    app_metadata = claims.get("app_metadata") or {}
    role = app_metadata.get("role") or "user"
    return Principal(
        user_id=claims["sub"],
        email=claims.get("email"),
        role=role,
        claims=claims,
    )
