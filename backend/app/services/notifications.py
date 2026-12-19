import base64
import hashlib
import hmac
import html
import json
from datetime import datetime

from ..clients import get_email_sender
from ..config import Settings
from ..errors import ApiError
from ..logging_utils import emit_metric, get_logger, log_event
from ..timeutil import SGT, now_ts

logger = get_logger("job_search.worker")

BACKOFF_SECONDS = (60, 300, 900)
MAX_ATTEMPTS = 3


class DeliveryCancelled(Exception):
    pass


def sign_unsubscribe_token(user_id: str, secret: str) -> str:
    payload = json.dumps({"uid": user_id}, separators=(",", ":")).encode()
    encoded = base64.urlsafe_b64encode(payload).rstrip(b"=").decode()
    signature = hmac.new(secret.encode(), encoded.encode(), hashlib.sha256).hexdigest()
    return f"{encoded}.{signature}"


def verify_unsubscribe_token(token: str, secret: str) -> str:
    try:
        encoded, signature = token.split(".", 1)
        expected = hmac.new(secret.encode(), encoded.encode(), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(signature, expected):
            raise ValueError("bad signature")
        raw = base64.urlsafe_b64decode(encoded + "=" * (-len(encoded) % 4))
        data = json.loads(raw.decode())
        user_id = data.get("uid")
        if not isinstance(user_id, str) or not user_id:
            raise ValueError("missing uid")
        return user_id
    except Exception as exc:
        raise ApiError(400, "Invalid unsubscribe token") from exc


def unsubscribe_link(settings: Settings, user_id: str) -> str:
    token = sign_unsubscribe_token(user_id, settings.unsubscribe_signing_key)
    return f"{settings.frontend_url.rstrip('/')}/unsubscribe?token={token}"


def _jobs_text(jobs: list[dict]) -> str:
    lines = []
    for job in jobs:
        lines.append(
            f"- {job.get('title', '')} at {job.get('company', '')} "
            f"({job.get('location', '')})"
        )
    return "\n".join(lines)


def _jobs_html(jobs: list[dict]) -> str:
    items = []
    for job in jobs:
        title = html.escape(str(job.get("title", "")))
        company = html.escape(str(job.get("company", "")))
        location = html.escape(str(job.get("location", "")))
        items.append(f"<li><strong>{title}</strong> at {company} - {location}</li>")
    return "<ul>" + "".join(items) + "</ul>"


def render_email(store, settings: Settings, item: dict) -> tuple[str, str, str, str, dict]:
    user = store.get_user(item["userId"])
    if not user or not user.get("email") or user.get("emailOptIn") is False:
        raise DeliveryCancelled("recipient_unavailable")
    to = user["email"]
    data = item.get("data") or {}
    template = item.get("template")
    link = unsubscribe_link(settings, item["userId"])
    footer = f"\n\nUnsubscribe: {link}"
    if template == "alert":
        jobs = data.get("jobs") or []
        search_name = str(data.get("searchName", "your saved search"))
        subject = f"{len(jobs)} new job match for {search_name}"
        body = f"New matches for {search_name}:\n\n{_jobs_text(jobs)}"
        html_body = (
            f"<p>New matches for {html.escape(search_name)}:</p>"
            f"{_jobs_html(jobs)}"
            f'<p><a href="{html.escape(link)}">Unsubscribe</a></p>'
        )
    elif template == "digest":
        jobs = data.get("jobs") or []
        summary = str(data.get("summary") or "Here are this week's job matches.")
        subject = "Your weekly job digest"
        body = f"{summary}\n\n{_jobs_text(jobs)}"
        html_body = (
            f"<p>{html.escape(summary)}</p>"
            f"{_jobs_html(jobs)}"
            f'<p><a href="{html.escape(link)}">Unsubscribe</a></p>'
        )
    elif template == "reminder":
        job_title = str(data.get("jobTitle", "Job"))
        company = str(data.get("company", ""))
        deadline_day = str(data.get("deadlineDay", ""))
        subject = f"Deadline reminder: {job_title} at {company}"
        body = (
            f"Reminder: your application for {job_title} at {company} "
            f"has a deadline on {deadline_day}."
        )
        html_body = (
            f"<p>{html.escape(body)}</p>"
            f'<p><a href="{html.escape(link)}">Unsubscribe</a></p>'
        )
    else:
        subject = "Notification"
        body = "You have a new notification."
        html_body = (
            f"<p>{body}</p>"
            f'<p><a href="{html.escape(link)}">Unsubscribe</a></p>'
        )
    headers = {
        "List-Unsubscribe": f"<{link}>",
        "List-Unsubscribe-Post": "List-Unsubscribe=One-Click",
    }
    return to, subject, body + footer, html_body, headers


def queue_email(
    store,
    settings: Settings,
    *,
    idempotency_key: str,
    user_id: str,
    template: str,
    data: dict,
    queue_name: str = "default",
) -> dict:
    now = now_ts()
    item = {
        "idempotencyKey": idempotency_key,
        "userId": user_id,
        "template": template,
        "data": data,
        "status": "PENDING",
        "attempts": 0,
        "queue": queue_name,
        "queueName": queue_name,
        "nextAttemptAt": now,
        "createdAt": now,
        "expiresAt": now + 30 * 86400,
    }
    store.put_outbox(item)
    return item


def drain_outbox(
    store,
    settings: Settings,
    email_sender=None,
    now: int | None = None,
    limit: int = 25,
) -> dict:
    if not settings.email_enabled:
        return {"skipped": True, "sent": 0, "failed": 0, "retried": 0, "cancelled": 0}
    now = now or now_ts()
    sender = email_sender or get_email_sender(settings)
    pending = store.pending_outbox("default", now, limit)
    sent = failed = retried = cancelled = 0
    for item in pending:
        key = item["idempotencyKey"]
        if not store.claim_outbox(key, now):
            continue
        attempts = int(item.get("attempts") or 0)
        try:
            to, subject, body, html_body, headers = render_email(store, settings, item)
            sender.send(to, subject, body, html_body, headers)
            store.finish_outbox(key, "SENT", attempts + 1, None, None)
            sent += 1
        except DeliveryCancelled as exc:
            store.finish_outbox(key, "CANCELLED", attempts, str(exc), None)
            cancelled += 1
        except Exception as exc:
            new_attempts = attempts + 1
            if new_attempts >= MAX_ATTEMPTS:
                store.finish_outbox(key, "FAILED", new_attempts, str(exc), None)
                log_event(logger, "outbox_failed", idempotencyKey=key, attempts=new_attempts)
                emit_metric("EmailFailed")
                failed += 1
            else:
                delay = BACKOFF_SECONDS[min(new_attempts - 1, len(BACKOFF_SECONDS) - 1)]
                store.finish_outbox(key, "PENDING", new_attempts, str(exc), now + delay)
                retried += 1
    return {
        "skipped": False,
        "sent": sent,
        "failed": failed,
        "retried": retried,
        "cancelled": cancelled,
    }


def cleanup_stuck_runs(store, now: int | None = None) -> int:
    now = now or now_ts()
    count = 0
    for run in store.list_runs_for_cleanup():
        status = run.get("status")
        updated = int(run.get("updatedAt") or run.get("createdAt") or 0)
        if status == "PENDING" and now - updated > 120:
            stale = True
        elif status == "RUNNING" and now - updated > 360:
            stale = True
        else:
            stale = False
        if not stale:
            continue
        failed = dict(run)
        failed["status"] = "FAILED"
        failed["error"] = "stuck"
        failed["updatedAt"] = now
        store.put_agent_run(run["userId"], run["runId"], failed)
        emit_metric("AssistantRunFailed")
        count += 1
    return count


def process_unsubscribe(store, settings: Settings, token: str) -> dict:
    user_id = verify_unsubscribe_token(token, settings.unsubscribe_signing_key)
    user = store.get_user(user_id)
    if not user:
        raise ApiError(404, "User not found")
    updated = dict(user)
    updated["emailOptIn"] = False
    updated["updatedAt"] = now_ts()
    store.put_user(user_id, updated)
    return {"unsubscribed": True}


def current_sgt_day(now: int) -> str:
    return datetime.fromtimestamp(now, tz=SGT).strftime("%Y-%m-%d")
