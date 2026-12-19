from ..cursor import paginate
from ..errors import ApiError
from ..models import ACTIVE_STATUSES, ApplicationCreate, ApplicationUpdate
from ..timeutil import day_string, now_ts
from .jobs import job_to_card


def _enrich(store, item: dict) -> dict:
    out = dict(item)
    job = store.get_job(item["jobId"])
    out["job"] = job_to_card(job) if job else None
    return out


def _apply_deadline(item: dict, job: dict) -> None:
    if job.get("deadline") is not None:
        deadline = int(job["deadline"])
        item["deadline"] = deadline
        if item.get("status") in ACTIVE_STATUSES:
            item["deadlineDay"] = day_string(deadline)
        else:
            item.pop("deadlineDay", None)
    else:
        item.pop("deadlineDay", None)


def list_applications(
    store,
    user_id: str,
    status: str | None = None,
    limit: int = 20,
    next_token: str | None = None,
    secret: str = "dev",
) -> dict:
    items = store.list_applications(user_id, status)
    items.sort(key=lambda i: int(i.get("updatedAt") or 0), reverse=True)
    enriched = [_enrich(store, item) for item in items]
    page, next_value = paginate(enriched, limit, next_token, secret)
    return {"items": page, "nextToken": next_value}


def create_application(
    store, user_id: str, body: ApplicationCreate, now: int | None = None
) -> dict:
    job = store.get_job(body.jobId)
    if not job:
        raise ApiError(404, "Job not found")
    now = now or now_ts()
    item: dict = {
        "status": body.status,
        "notes": body.notes,
        "createdAt": now,
        "updatedAt": now,
    }
    if body.status != "saved":
        item["appliedAt"] = now
    _apply_deadline(item, job)
    store.put_application(user_id, body.jobId, item)
    return _enrich(store, {**item, "userId": user_id, "jobId": body.jobId})


def update_application(
    store, user_id: str, job_id: str, body: ApplicationUpdate, now: int | None = None
) -> dict:
    existing = store.get_application(user_id, job_id)
    if not existing:
        raise ApiError(404, "Application not found")
    job = store.get_job(job_id) or {}
    now = now or now_ts()
    item = dict(existing)
    if body.status is not None:
        item["status"] = body.status
        if body.status != "saved" and not item.get("appliedAt"):
            item["appliedAt"] = now
        _apply_deadline(item, job)
    if body.notes is not None:
        item["notes"] = body.notes
    item["updatedAt"] = now
    store.put_application(user_id, job_id, item)
    return _enrich(store, item)


def list_applications_for_agent(store, user_id: str) -> list[dict]:
    items = store.list_applications(user_id)
    items.sort(key=lambda i: int(i.get("updatedAt") or 0), reverse=True)
    return items[:20]
