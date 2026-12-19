import json
import sys
import time
from pathlib import Path

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

from app.auth import clear_jwks_cache
from app.clients import reset_client_overrides
from app.config import clear_ssm_cache
from app.store import get_store, reset_store

SEED_PATH = BACKEND_DIR / "app" / "seed" / "jobs_seed.json"

TABLE_ENV_KEYS = (
    "USERS_TABLE",
    "JOBS_TABLE",
    "APPLICATIONS_TABLE",
    "SAVED_SEARCHES_TABLE",
    "AGENT_RUNS_TABLE",
    "OUTBOX_TABLE",
)


def seed_jobs(store) -> None:
    data = json.loads(SEED_PATH.read_text(encoding="utf-8"))
    for job in data["jobs"]:
        store.put_job(job)


def make_token(
    private_key,
    user_id: str = "user-1",
    email: str = "one@example.com",
    role: str = "user",
    exp_offset: int = 3600,
) -> str:
    now = int(time.time())
    payload = {
        "sub": user_id,
        "email": email,
        "aud": "authenticated",
        "iss": "https://test.supabase.co/auth/v1",
        "iat": now,
        "exp": now + exp_offset,
        "app_metadata": {"role": role},
    }
    return jwt.encode(payload, private_key, algorithm="RS256", headers={"kid": "test-key"})


@pytest.fixture()
def auth_env(monkeypatch):
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    public_key = private_key.public_key()
    jwk = json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(public_key))
    jwk.update({"kid": "test-key", "use": "sig", "alg": "RS256"})
    monkeypatch.setenv("JWKS_JSON", json.dumps({"keys": [jwk]}))
    monkeypatch.setenv("SUPABASE_URL", "https://test.supabase.co")
    return private_key


@pytest.fixture()
def sign(auth_env):
    def _sign(
        user_id: str = "user-1",
        role: str = "user",
        email: str = "one@example.com",
        exp_offset: int = 3600,
    ) -> str:
        return make_token(
            auth_env,
            user_id=user_id,
            email=email,
            role=role,
            exp_offset=exp_offset,
        )

    return _sign


@pytest.fixture()
def store(monkeypatch):
    for key in TABLE_ENV_KEYS:
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv("STORE_MODE", "memory")
    monkeypatch.setenv("UNSUBSCRIBE_SIGNING_KEY", "test-secret")
    monkeypatch.setenv("AGENT_ENABLED", "true")
    monkeypatch.setenv("EMAIL_ENABLED", "true")
    monkeypatch.setenv("ALERT_MIN_SCORE", "0.0")
    monkeypatch.setenv("USER_DAILY_RUN_LIMIT", "20")
    monkeypatch.setenv("GLOBAL_DAILY_RUN_LIMIT", "100")
    reset_store()
    reset_client_overrides()
    clear_ssm_cache()
    memory_store = get_store()
    yield memory_store
    reset_store()
    reset_client_overrides()


@pytest.fixture()
def client(monkeypatch, auth_env, store):
    monkeypatch.setenv("STORE_MODE", "memory")
    monkeypatch.setenv("UNSUBSCRIBE_SIGNING_KEY", "test-secret")
    monkeypatch.setenv("AGENT_ENABLED", "true")
    monkeypatch.setenv("EMAIL_ENABLED", "true")
    monkeypatch.setenv("ALERT_MIN_SCORE", "0.0")
    monkeypatch.setenv("USER_DAILY_RUN_LIMIT", "20")
    monkeypatch.setenv("GLOBAL_DAILY_RUN_LIMIT", "100")
    clear_jwks_cache()
    from fastapi.testclient import TestClient

    from app.main import app

    seed_jobs(store)
    with TestClient(app) as test_client:
        test_client.store = store
        yield test_client
