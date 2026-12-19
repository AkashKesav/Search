import json
from datetime import datetime, timedelta

from ..clients import get_model
from ..config import Settings
from ..models import ACTIVE_STATUSES
from ..timeutil import SGT, compute_next_run, now_ts, sgt_date
from . import notifications
from .indexer import apply_job_change, job_kb_hash
from .jobs import job_to_card, search_for_alerts
from .search import search_candidates


def run_task(name: str, store, settings: Settings, now: int | None = None) -> dict:
    now = now or now_ts()
    if name == "outbox_drain":
        return task_outbox_drain(store, settings, now)
    if name == "job_maintenance":
        return task_job_maintenance(store, settings, now)
    if name == "search_alerts":
        return task_search_alerts(store, settings, now)
    if name == "deadline_reminders":
        return task_deadline_reminders(store, settings, now)
    if name == "weekly_digest":
        return task_weekly_digest(store, settings, now)
    raise ValueError(f"Unknown task: {name}")


def task_outbox_drain(store, settings: Settings, now: int) -> dict:
    stuck = notifications.cleanup_stuck_runs(store, now)
    drain = notifications.drain_outbox(store, settings, now=now)
    return {"stuckRunsFailed": stuck, **drain}


def task_job_maintenance(store, settings: Settings, now: int) -> dict:
    expired = 0
    for job in store.query_jobs_by_status("OPEN"):
        deadline = job.get("deadline")
        if deadline is not None and int(deadline) < now:
            updated = dict(job)
            updated["status"] = "EXPIRED"
            store.put_job(updated)
            apply_job_change(store, job["jobId"], job, updated, now)
            expired += 1
    reindexed = 0
    for job in store.query_jobs_by_status("OPEN"):
        if job.get("kbHash") != job_kb_hash(job) or not job.get("kbSyncedAt"):
            apply_job_change(store, job["jobId"], None, job, now)
            reindexed += 1
    return {"expired": expired, "reindexed": reindexed}


def task_search_alerts(store, settings: Settings, now: int) -> dict:
    queued = 0
    for frequency in ("daily", "weekly"):
        for search in store.query_due_searches(frequency, now):
            ranked = search_for_alerts(store, settings, search, now)
            query = (search.get("filters") or {}).get("q", "")
            matches = [
                (job, score)
                for job, score in ranked
                if not query or score >= settings.alert_min_score
            ]
            top = [job_to_card(job) for job, _ in matches[:5]]
            if top:
                key = f"alert#{search['searchId']}#{sgt_date(now)}"
                notifications.queue_email(
                    store,
                    settings,
                    idempotency_key=key,
                    user_id=search["userId"],
                    template="alert",
                    data={"searchName": search.get("name", "saved search"), "jobs": top},
                )
                queued += 1
            updated = dict(search)
            updated["lastRunAt"] = now
            updated["nextRunAt"] = compute_next_run(search.get("frequency", frequency), now)
            updated["updatedAt"] = now
            store.put_saved_search(search["userId"], search["searchId"], updated)
    return {"queued": queued}


def task_deadline_reminders(store, settings: Settings, now: int) -> dict:
    target_day = (datetime.fromtimestamp(now, tz=SGT) + timedelta(days=3)).strftime(
        "%Y-%m-%d"
    )
    queued = 0
    for app_item in store.applications_by_deadline_day(target_day):
        if app_item.get("status") not in ACTIVE_STATUSES:
            continue
        job = store.get_job(app_item["jobId"]) or {}
        key = f"reminder#{app_item['userId']}#{app_item['jobId']}#{target_day}"
        notifications.queue_email(
            store,
            settings,
            idempotency_key=key,
            user_id=app_item["userId"],
            template="reminder",
            data={
                "jobId": app_item["jobId"],
                "jobTitle": job.get("title", ""),
                "company": job.get("company", ""),
                "deadline": app_item.get("deadline"),
                "deadlineDay": target_day,
                "status": app_item.get("status"),
            },
        )
        queued += 1
    return {"queued": queued, "day": target_day}


def task_weekly_digest(store, settings: Settings, now: int) -> dict:
    weekly = store.query_due_searches("weekly", now + 10 * 365 * 86400)
    by_user: dict[str, list[dict]] = {}
    for search in weekly:
        by_user.setdefault(search["userId"], []).append(search)
    queued = 0
    for user_id, searches in by_user.items():
        seen: dict[str, tuple[dict, float]] = {}
        for search in searches:
            filters = dict(search.get("filters") or {})
            filters.pop("postedAfter", None)
            ranked = search_candidates(
                store,
                settings,
                query=filters.get("q", ""),
                filters=filters,
                now=now,
            )
            for job, score in ranked[:5]:
                if job["jobId"] not in seen:
                    seen[job["jobId"]] = (job, score)
        if not seen:
            continue
        top_jobs = [
            job_to_card(job)
            for job, _ in sorted(seen.values(), key=lambda pair: pair[1], reverse=True)[:5]
        ]
        summary = "Here are your top job matches this week."
        if settings.agent_enabled:
            try:
                model = get_model(settings)
                prompt = (
                    "Summarize these job matches in two or three short sentences:\n"
                    + json.dumps(top_jobs)
                )
                resp = model.converse(
                    system=[
                        {
                            "text": "You are a concise career assistant. Summarize the provided jobs."
                        }
                    ],
                    messages=[{"role": "user", "content": [{"text": prompt}]}],
                )
                content = (
                    ((resp.get("output") or {}).get("message") or {}).get("content") or []
                )
                text = " ".join(
                    block.get("text", "")
                    for block in content
                    if isinstance(block, dict) and block.get("text")
                ).strip()
                if text:
                    summary = text
            except Exception:
                pass
        key = f"digest#{user_id}#{sgt_date(now)}"
        notifications.queue_email(
            store,
            settings,
            idempotency_key=key,
            user_id=user_id,
            template="digest",
            data={"jobs": top_jobs, "summary": summary},
        )
        queued += 1
    return {"queued": queued}
