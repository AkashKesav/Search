import time

from ..auth import Principal
from ..cursor import paginate
from ..errors import ApiError
from ..models import JobIn
from ..timeutil import day_string, now_ts
from .indexer import job_kb_hash
from .search import search_candidates


def job_to_card(job: dict) -> dict:
    return {
        "jobId": job["jobId"],
        "title": job.get("title", ""),
        "company": job.get("company", ""),
        "location": job.get("location", ""),
        "country": job.get("country", ""),
        "remote": bool(job.get("remote")),
        "seniority": job.get("seniority", ""),
        "visaSponsorship": bool(job.get("visaSponsorship")),
        "salaryMin": job.get("salaryMin"),
        "salaryMax": job.get("salaryMax"),
        "deadline": job.get("deadline"),
        "tags": list(job.get("tags") or []),
        "postedAt": int(job.get("postedAt") or 0),
        "status": job.get("status", "OPEN"),
        "url": job.get("url", ""),
    }


def job_to_detail(job: dict, saved: bool = False) -> dict:
    item = job_to_card(job)
    item["description"] = job.get("description", "")
    item["saved"] = saved
    return item


HIDDEN_STATUSES = {"applied", "interview", "offer", "rejected", "withdrawn"}


def personalize_ranked(store, user_id: str, ranked: list[tuple[dict, float]]):
    applications = store.list_applications(user_id)
    hidden = {
        app["jobId"] for app in applications if app.get("status") in HIDDEN_STATUSES
    }
    saved = {app["jobId"] for app in applications if app.get("status") == "saved"}
    output = []
    for job, score in ranked:
        if job["jobId"] in hidden:
            continue
        card = job_to_card(job)
        card["saved"] = job["jobId"] in saved
        output.append((card, score))
    return output


def list_jobs(
    store,
    settings,
    query: str = "",
    filters: dict | None = None,
    limit: int = 20,
    next_token: str | None = None,
    principal: Principal | None = None,
) -> dict:
    ranked = search_candidates(store, settings, query=query, filters=filters or {})
    if principal is not None:
        items = [card for card, _ in personalize_ranked(store, principal.user_id, ranked)]
    else:
        items = [job_to_card(job) for job, _ in ranked]
    page, next_value = paginate(items, limit, next_token, settings.unsubscribe_signing_key)
    return {"items": page, "nextToken": next_value}


def profile_query(user: dict) -> str:
    parts: list[str] = []
    parts.extend(str(s) for s in (user.get("skills") or []))
    parts.extend(str(s) for s in (user.get("targetRoles") or []))
    parts.extend(str(s) for s in (user.get("locations") or []))
    resume = str(user.get("resumeText") or "")
    if resume:
        parts.append(resume[:1000])
    return " ".join(p for p in parts if p).strip()


def recommend_jobs(
    store,
    settings,
    principal: Principal,
    limit: int = 20,
    next_token: str | None = None,
) -> dict:
    user = store.get_user(principal.user_id) or {}
    query = profile_query(user)
    filters: dict = {}
    if user.get("needsVisaSponsorship"):
        filters["visa"] = True
    ranked = search_candidates(store, settings, query=query, filters=filters)
    personalized = personalize_ranked(store, principal.user_id, ranked)
    items = [card for card, _ in personalized]
    page, next_value = paginate(items, limit, next_token, settings.unsubscribe_signing_key)
    return {"items": page, "nextToken": next_value}


def get_job_detail(store, job_id: str, principal: Principal | None = None) -> dict:
    job = store.get_job(job_id)
    if not job:
        raise ApiError(404, "Job not found")
    saved = False
    if principal is not None:
        app = store.get_application(principal.user_id, job_id)
        saved = bool(app and app.get("status") == "saved")
    return job_to_detail(job, saved=saved)


def save_job(store, user_id: str, job_id: str, now: int | None = None) -> dict:
    job = store.get_job(job_id)
    if not job:
        raise ApiError(404, "Job not found")
    existing = store.get_application(user_id, job_id)
    if existing:
        return existing
    now = now or now_ts()
    item = {
        "status": "saved",
        "notes": "",
        "savedAt": now,
        "createdAt": now,
        "updatedAt": now,
    }
    if job.get("deadline") is not None:
        deadline = int(job["deadline"])
        item["deadline"] = deadline
        item["deadlineDay"] = day_string(deadline)
    store.put_application(user_id, job_id, item)
    return {**item, "userId": user_id, "jobId": job_id}


def unsave_job(store, user_id: str, job_id: str) -> dict:
    store.delete_application(user_id, job_id)
    return {"saved": False, "jobId": job_id}


def bulk_load_jobs(store, jobs: list[JobIn]) -> dict:
    created = 0
    updated = 0
    for job_in in jobs:
        job = job_in.model_dump()
        existing = store.get_job(job["jobId"])
        new_hash = job_kb_hash(job)
        job["kbHash"] = new_hash
        if existing:
            updated += 1
            if existing.get("kbHash") == new_hash and existing.get("kbSyncedAt") is not None:
                job["kbSyncedAt"] = existing["kbSyncedAt"]
        else:
            created += 1
        store.put_job(job)
    return {"created": created, "updated": updated}


def search_for_alerts(store, settings, search: dict, now: int):
    filters = dict(search.get("filters") or {})
    if search.get("lastRunAt") is not None:
        filters["postedAfter"] = int(search["lastRunAt"])
    query = filters.get("q", "")
    return search_candidates(store, settings, query=query, filters=filters, now=now)


def current_time_now() -> int:
    return int(time.time())
