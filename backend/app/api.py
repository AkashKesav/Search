import json
import time
import uuid

import boto3
from fastapi import BackgroundTasks, Depends, FastAPI, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .auth import Principal, verify_token
from .config import Settings, get_settings
from .cursor import paginate
from .errors import ApiError
from .logging_utils import get_logger, log_event
from .models import (
    AdminJobsRequest,
    AgentRunCreate,
    ApplicationCreate,
    ApplicationStatus,
    ApplicationUpdate,
    ConfirmActionsRequest,
    ProfileUpdate,
    SavedSearchCreate,
    SavedSearchUpdate,
    UnsubscribeRequest,
)
from .services import agent as agent_service
from .services import applications as applications_service
from .services import jobs as jobs_service
from .services import notifications as notifications_service
from .services import profile as profile_service
from .services import searches as searches_service
from .store import get_store
from .timeutil import now_ts

logger = get_logger("job_search.api")

app = FastAPI(title="Job Search Platform API", version="1.0.0")

_settings = get_settings()
if _settings.cors_origins:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[origin.strip() for origin in _settings.cors_origins.split(",") if origin.strip()],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )


@app.exception_handler(ApiError)
async def api_error_handler(request: Request, exc: ApiError):
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})


@app.middleware("http")
async def request_middleware(request: Request, call_next):
    settings = get_settings()
    request_id = str(uuid.uuid4())
    start = time.perf_counter()
    if (
        settings.origin_header
        and request.url.path.startswith("/api")
        and request.headers.get("x-origin-verify") != settings.origin_header
    ):
        response = JSONResponse(status_code=403, content={"detail": "Forbidden"})
    else:
        response = await call_next(request)
    response.headers["x-request-id"] = request_id
    elapsed_ms = round((time.perf_counter() - start) * 1000, 1)
    log_event(
        logger,
        "request",
        requestId=request_id,
        method=request.method,
        path=request.url.path,
        status=response.status_code,
        latencyMs=elapsed_ms,
        userId=getattr(request.state, "user_id", None),
    )
    return response


def get_store_dep():
    return get_store()


def get_settings_dep() -> Settings:
    return get_settings()


def _bearer_token(request: Request) -> str | None:
    header = request.headers.get("authorization")
    if not header:
        return None
    scheme, _, token = header.partition(" ")
    if scheme.lower() != "bearer" or not token.strip():
        raise ApiError(401, "Invalid authorization header")
    return token.strip()


def optional_principal(request: Request) -> Principal | None:
    token = _bearer_token(request)
    if not token:
        return None
    principal = verify_token(token, get_settings())
    request.state.user_id = principal.user_id
    return principal


def require_principal(request: Request) -> Principal:
    principal = optional_principal(request)
    if principal is None:
        raise ApiError(401, "Not authenticated")
    return principal


def require_admin(request: Request) -> Principal:
    principal = require_principal(request)
    if principal.role != "admin":
        raise ApiError(403, "Admin role required")
    return principal


@app.get("/api/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/me")
def read_me(
    principal: Principal = Depends(require_principal),
    store=Depends(get_store_dep),
):
    return profile_service.get_me(store, principal)


@app.patch("/api/me")
def patch_me(
    body: ProfileUpdate,
    principal: Principal = Depends(require_principal),
    store=Depends(get_store_dep),
):
    return profile_service.update_profile(store, principal, body)


@app.delete("/api/me")
def delete_me(
    principal: Principal = Depends(require_principal),
    store=Depends(get_store_dep),
    settings: Settings = Depends(get_settings_dep),
):
    return profile_service.delete_account(store, principal, settings)


@app.get("/api/jobs")
def list_jobs(
    q: str = "",
    remote: bool | None = None,
    seniority: str | None = None,
    visa: bool | None = None,
    country: str | None = None,
    minSalary: int | None = Query(default=None, ge=0),
    tags: list[str] = Query(default=[]),
    deadlineBefore: int | None = None,
    limit: int = Query(default=20, ge=1, le=50),
    nextToken: str | None = None,
    principal: Principal | None = Depends(optional_principal),
    store=Depends(get_store_dep),
    settings: Settings = Depends(get_settings_dep),
):
    filters = {
        "remote": remote,
        "seniority": seniority,
        "visa": visa,
        "country": country,
        "minSalary": minSalary,
        "tags": tags,
        "deadlineBefore": deadlineBefore,
    }
    filters = {k: v for k, v in filters.items() if v is not None and v != []}
    return jobs_service.list_jobs(
        store,
        settings,
        query=q,
        filters=filters,
        limit=limit,
        next_token=nextToken,
        principal=principal,
    )


@app.get("/api/jobs/recommended")
def recommended_jobs(
    limit: int = Query(default=20, ge=1, le=50),
    nextToken: str | None = None,
    principal: Principal = Depends(require_principal),
    store=Depends(get_store_dep),
    settings: Settings = Depends(get_settings_dep),
):
    return jobs_service.recommend_jobs(
        store, settings, principal, limit=limit, next_token=nextToken
    )


@app.get("/api/jobs/{jobId}")
def get_job(
    jobId: str,
    principal: Principal | None = Depends(optional_principal),
    store=Depends(get_store_dep),
):
    return jobs_service.get_job_detail(store, jobId, principal)


@app.post("/api/jobs/{jobId}/save")
def save_job(
    jobId: str,
    principal: Principal = Depends(require_principal),
    store=Depends(get_store_dep),
):
    return jobs_service.save_job(store, principal.user_id, jobId)


@app.delete("/api/jobs/{jobId}/save")
def unsave_job(
    jobId: str,
    principal: Principal = Depends(require_principal),
    store=Depends(get_store_dep),
):
    return jobs_service.unsave_job(store, principal.user_id, jobId)


@app.get("/api/applications")
def list_applications(
    status: ApplicationStatus | None = None,
    limit: int = Query(default=20, ge=1, le=50),
    nextToken: str | None = None,
    principal: Principal = Depends(require_principal),
    store=Depends(get_store_dep),
    settings: Settings = Depends(get_settings_dep),
):
    return applications_service.list_applications(
        store,
        principal.user_id,
        status=status,
        limit=limit,
        next_token=nextToken,
        secret=settings.unsubscribe_signing_key,
    )


@app.post("/api/applications", status_code=201)
def create_application(
    body: ApplicationCreate,
    principal: Principal = Depends(require_principal),
    store=Depends(get_store_dep),
):
    return applications_service.create_application(store, principal.user_id, body)


@app.patch("/api/applications/{jobId}")
def update_application(
    jobId: str,
    body: ApplicationUpdate,
    principal: Principal = Depends(require_principal),
    store=Depends(get_store_dep),
):
    return applications_service.update_application(store, principal.user_id, jobId, body)


@app.get("/api/saved-searches")
def list_saved_searches(
    limit: int = Query(default=20, ge=1, le=50),
    nextToken: str | None = None,
    principal: Principal = Depends(require_principal),
    store=Depends(get_store_dep),
    settings: Settings = Depends(get_settings_dep),
):
    return searches_service.list_saved_searches(
        store,
        principal.user_id,
        limit=limit,
        next_token=nextToken,
        secret=settings.unsubscribe_signing_key,
    )


@app.post("/api/saved-searches", status_code=201)
def create_saved_search(
    body: SavedSearchCreate,
    principal: Principal = Depends(require_principal),
    store=Depends(get_store_dep),
):
    return searches_service.create_saved_search(store, principal.user_id, body)


@app.patch("/api/saved-searches/{searchId}")
def update_saved_search(
    searchId: str,
    body: SavedSearchUpdate,
    principal: Principal = Depends(require_principal),
    store=Depends(get_store_dep),
):
    return searches_service.update_saved_search(store, principal.user_id, searchId, body)


@app.delete("/api/saved-searches/{searchId}")
def delete_saved_search(
    searchId: str,
    principal: Principal = Depends(require_principal),
    store=Depends(get_store_dep),
):
    return searches_service.delete_saved_search(store, principal.user_id, searchId)


@app.get("/api/agent/runs")
def list_agent_runs(
    limit: int = Query(default=20, ge=1, le=50),
    nextToken: str | None = None,
    principal: Principal = Depends(require_principal),
    store=Depends(get_store_dep),
    settings: Settings = Depends(get_settings_dep),
):
    return agent_service.list_runs(
        store,
        principal.user_id,
        limit=limit,
        next_token=nextToken,
        secret=settings.unsubscribe_signing_key,
    )


@app.post("/api/agent/runs", status_code=202)
def start_agent_run(
    body: AgentRunCreate,
    background_tasks: BackgroundTasks,
    principal: Principal = Depends(require_principal),
    store=Depends(get_store_dep),
    settings: Settings = Depends(get_settings_dep),
):
    def invoker(run: dict) -> None:
        if settings.worker_function_name:
            client = boto3.client("lambda", region_name=settings.aws_region)
            client.invoke(
                FunctionName=settings.worker_function_name,
                InvocationType="Event",
                Payload=json.dumps({"userId": run["userId"], "runId": run["runId"]}).encode(),
            )
        else:
            background_tasks.add_task(agent_service.execute_run, run["userId"], run["runId"])

    run, _ = agent_service.start_run(store, settings, principal, body, invoker)
    return agent_service.public_run(run)


@app.get("/api/agent/runs/{runId}")
def get_agent_run(
    runId: str,
    principal: Principal = Depends(require_principal),
    store=Depends(get_store_dep),
):
    return agent_service.get_run(store, principal.user_id, runId)


@app.post("/api/agent/runs/{runId}/confirm")
def confirm_agent_run(
    runId: str,
    body: ConfirmActionsRequest | None = None,
    principal: Principal = Depends(require_principal),
    store=Depends(get_store_dep),
    settings: Settings = Depends(get_settings_dep),
):
    action_ids = body.actionIds if body is not None else None
    return agent_service.confirm_run(store, settings, principal, runId, action_ids)


@app.post("/api/unsubscribe")
def unsubscribe(
    body: UnsubscribeRequest | None = None,
    token: str | None = None,
    store=Depends(get_store_dep),
    settings: Settings = Depends(get_settings_dep),
):
    raw = body.token if body is not None else token
    if not raw:
        raise ApiError(400, "Missing token")
    return notifications_service.process_unsubscribe(store, settings, raw)


@app.post("/api/admin/jobs")
def admin_bulk_jobs(
    body: AdminJobsRequest,
    principal: Principal = Depends(require_admin),
    store=Depends(get_store_dep),
):
    return jobs_service.bulk_load_jobs(store, body.jobs)


@app.get("/api/admin/outbox")
def admin_outbox(
    limit: int = Query(default=20, ge=1, le=50),
    nextToken: str | None = None,
    principal: Principal = Depends(require_admin),
    store=Depends(get_store_dep),
    settings: Settings = Depends(get_settings_dep),
):
    items = store.list_outbox()
    items.sort(key=lambda item: int(item.get("createdAt") or 0), reverse=True)
    page, next_value = paginate(
        items, limit, nextToken, settings.unsubscribe_signing_key
    )
    return {"items": page, "nextToken": next_value}


@app.post("/api/admin/outbox/{key}/retry")
def admin_outbox_retry(
    key: str,
    principal: Principal = Depends(require_admin),
    store=Depends(get_store_dep),
):
    item = store.get_outbox(key)
    if not item:
        raise ApiError(404, "Outbox item not found")
    if item.get("status") != "FAILED":
        raise ApiError(409, "Only failed emails can be retried")
    store.retry_outbox(key, now_ts())
    return store.get_outbox(key)
