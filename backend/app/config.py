import os
import time
from dataclasses import dataclass

import boto3

_ssm_cache: dict[str, tuple[float, str]] = {}


def clear_ssm_cache() -> None:
    _ssm_cache.clear()


def _ssm_value(prefix: str, name: str, ttl: int, default: str = "") -> str:
    key = f"{prefix}/{name}"
    cached = _ssm_cache.get(key)
    if cached and cached[0] > time.time():
        return cached[1]
    value = default
    try:
        client = boto3.client("ssm")
        resp = client.get_parameters(Names=[key], WithDecryption=True)
        params = resp.get("Parameters", [])
        if params:
            value = params[0]["Value"]
    except Exception:
        value = default
    _ssm_cache[key] = (time.time() + ttl, value)
    return value


def _env_bool(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _secret_or_env(name: str, prefix: str, default: str = "") -> str:
    value = os.getenv(name)
    if value:
        return value
    if os.getenv("AWS_LAMBDA_FUNCTION_NAME"):
        return _ssm_value(prefix, name, 3600, default)
    return default


def _switch(name: str, prefix: str) -> bool:
    value = os.getenv(name)
    if value is not None:
        return value.strip().lower() in {"1", "true", "yes", "on"}
    if os.getenv("AWS_LAMBDA_FUNCTION_NAME"):
        raw = _ssm_value(prefix, name, 60, "true")
        return raw.strip().lower() in {"1", "true", "yes", "on"}
    return True


def _table(env_name: str, project: str, suffix: str) -> str:
    return os.getenv(env_name, f"{project}-{suffix}")


@dataclass(frozen=True)
class Settings:
    aws_region: str
    project_name: str
    ssm_prefix: str
    store_mode: str
    users_table: str
    jobs_table: str
    applications_table: str
    saved_searches_table: str
    agent_runs_table: str
    outbox_table: str
    supabase_url: str
    supabase_jwt_aud: str
    supabase_service_key: str
    unsubscribe_signing_key: str
    origin_header: str
    agent_enabled: bool
    email_enabled: bool
    bedrock_model_id: str
    guardrail_id: str
    guardrail_version: str
    knowledge_base_id: str
    kb_data_source_id: str
    worker_function_name: str
    ses_from_email: str
    ses_configuration_set: str
    frontend_url: str
    cors_origins: str
    user_daily_run_limit: int
    global_daily_run_limit: int
    alert_min_score: float
    jwks_json: str

    @property
    def jwks_url(self) -> str:
        return f"{self.supabase_url.rstrip('/')}/auth/v1/.well-known/jwks.json"

    @property
    def jwt_issuer(self) -> str:
        return f"{self.supabase_url.rstrip('/')}/auth/v1"

    @property
    def use_aws(self) -> bool:
        return self.store_mode == "dynamodb"


def get_settings() -> Settings:
    project = os.getenv("PROJECT_NAME", "job-search")
    prefix = os.getenv("SSM_PREFIX", f"/{project}")
    store_mode = os.getenv("STORE_MODE") or ("dynamodb" if os.getenv("USERS_TABLE") else "memory")
    return Settings(
        aws_region=os.getenv("AWS_REGION", "ap-southeast-2"),
        project_name=project,
        ssm_prefix=prefix,
        store_mode=store_mode,
        users_table=_table("USERS_TABLE", project, "users"),
        jobs_table=_table("JOBS_TABLE", project, "jobs"),
        applications_table=_table("APPLICATIONS_TABLE", project, "applications"),
        saved_searches_table=_table("SAVED_SEARCHES_TABLE", project, "saved-searches"),
        agent_runs_table=_table("AGENT_RUNS_TABLE", project, "agent-runs"),
        outbox_table=_table("OUTBOX_TABLE", project, "outbox"),
        supabase_url=os.getenv("SUPABASE_URL", "http://localhost:9999"),
        supabase_jwt_aud=os.getenv("SUPABASE_JWT_AUD", "authenticated"),
        supabase_service_key=_secret_or_env("SUPABASE_SERVICE_KEY", prefix),
        unsubscribe_signing_key=_secret_or_env(
            "UNSUBSCRIBE_SIGNING_KEY", prefix, "dev-unsubscribe-key"
        ),
        origin_header=_secret_or_env("ORIGIN_HEADER", prefix),
        agent_enabled=_switch("AGENT_ENABLED", prefix),
        email_enabled=_switch("EMAIL_ENABLED", prefix),
        bedrock_model_id=os.getenv(
            "BEDROCK_MODEL_ID", "au.anthropic.claude-haiku-4-5-20251001-v1:0"
        ),
        guardrail_id=os.getenv("BEDROCK_GUARDRAIL_ID", ""),
        guardrail_version=os.getenv("BEDROCK_GUARDRAIL_VERSION", ""),
        knowledge_base_id=os.getenv("KNOWLEDGE_BASE_ID", ""),
        kb_data_source_id=os.getenv("KB_DATA_SOURCE_ID", ""),
        worker_function_name=os.getenv("WORKER_FUNCTION_NAME", ""),
        ses_from_email=os.getenv("SES_FROM_EMAIL", "no-reply@example.com"),
        ses_configuration_set=os.getenv("SES_CONFIGURATION_SET", ""),
        frontend_url=os.getenv("FRONTEND_URL", "http://localhost:3000"),
        cors_origins=os.getenv("CORS_ORIGINS", ""),
        user_daily_run_limit=int(os.getenv("USER_DAILY_RUN_LIMIT", "20")),
        global_daily_run_limit=int(os.getenv("GLOBAL_DAILY_RUN_LIMIT", "100")),
        alert_min_score=float(os.getenv("ALERT_MIN_SCORE", "0.35")),
        jwks_json=os.getenv("JWKS_JSON", ""),
    )
