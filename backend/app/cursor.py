import base64
import hashlib
import hmac
import json

from .errors import ApiError


def _b64e(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def _b64d(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def encode_cursor(payload: dict, secret: str) -> str:
    raw = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode()
    sig = hmac.new(secret.encode(), raw, hashlib.sha256).digest()
    return f"{_b64e(raw)}.{_b64e(sig)}"


def decode_cursor(token: str, secret: str) -> dict:
    try:
        raw_b64, sig_b64 = token.split(".", 1)
        raw = _b64d(raw_b64)
        expected = hmac.new(secret.encode(), raw, hashlib.sha256).digest()
        if not hmac.compare_digest(_b64d(sig_b64), expected):
            raise ValueError("bad signature")
        data = json.loads(raw.decode())
        if not isinstance(data, dict):
            raise ValueError("bad payload")
        return data
    except Exception as exc:
        raise ApiError(400, "Invalid nextToken") from exc


def paginate(items: list, limit: int, next_token: str | None, secret: str):
    offset = 0
    if next_token:
        offset = int(decode_cursor(next_token, secret).get("o", 0))
    page = items[offset : offset + limit]
    next_value = None
    if offset + limit < len(items):
        next_value = encode_cursor({"o": offset + limit}, secret)
    return page, next_value
