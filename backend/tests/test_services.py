from datetime import datetime, timedelta

from boto3.dynamodb.types import TypeSerializer

from app.clients import get_stub_email, get_stub_kb
from app.config import get_settings
from app.services import notifications, tasks
from app.services.indexer import apply_job_change, handle_stream_event, job_kb_hash
from app.services.search import search_candidates
from app.timeutil import SGT, compute_next_run, now_ts


def make_job(job_id: str = "j1", **overrides) -> dict:
    now = now_ts()
    job = {
        "jobId": job_id,
        "title": "Machine Learning Engineer",
        "company": "Acme",
        "location": "Sydney",
        "country": "AU",
        "remote": True,
        "seniority": "mid",
        "visaSponsorship": True,
        "salaryMin": 120000,
        "salaryMax": 150000,
        "deadline": now + 5 * 86400,
        "tags": ["machine learning", "python"],
        "description": "Build machine learning models in Python",
        "status": "OPEN",
        "postedAt": now - 3600,
        "url": "",
    }
    job.update(overrides)
    return job


def test_indexer_add_change_close_reopen_delete(store):
    kb = get_stub_kb()
    job = make_job("j1")
    store.put_job(job)
    assert apply_job_change(store, "j1", None, job, now=now_ts())["action"] == "add"
    assert "j1" in kb.documents
    stored = store.get_job("j1")
    assert stored["kbSyncedAt"] and stored["kbHash"] == job_kb_hash(job)
    skip = apply_job_change(store, "j1", stored, {**stored, "title": stored["title"]}, now=now_ts())
    assert skip["action"] == "skip"
    changed = {**stored, "description": "Build large language models"}
    assert apply_job_change(store, "j1", stored, changed, now=now_ts())["action"] == "reindex"
    closed = {**store.get_job("j1"), "status": "CLOSED"}
    assert apply_job_change(store, "j1", store.get_job("j1"), closed, now=now_ts())["action"] == "delete"
    assert "j1" not in kb.documents
    reopened = {**store.get_job("j1"), "status": "OPEN"}
    assert apply_job_change(store, "j1", store.get_job("j1"), reopened, now=now_ts())["action"] == "add"
    assert "j1" in kb.documents
    assert apply_job_change(store, "j1", store.get_job("j1"), None, now=now_ts())["action"] == "delete"
    assert "j1" not in kb.documents


def test_stream_event_handler(store):
    kb = get_stub_kb()
    serializer = TypeSerializer()
    job = make_job("s1")
    image = {key: serializer.serialize(value) for key, value in job.items()}
    event = {
        "Records": [
            {
                "eventName": "INSERT",
                "dynamodb": {"Keys": {"jobId": {"S": "s1"}}, "NewImage": image},
            }
        ]
    }
    results = handle_stream_event(event, store)
    assert results[0]["action"] == "add"
    assert "s1" in kb.documents
    remove_event = {
        "Records": [
            {
                "eventName": "REMOVE",
                "dynamodb": {"Keys": {"jobId": {"S": "s1"}}},
            }
        ]
    }
    results = handle_stream_event(remove_event, store)
    assert results[0]["action"] == "delete"
    assert "s1" not in kb.documents


def test_outbox_send_and_idempotency(store):
    settings = get_settings()
    store.put_user("u1", {"email": "u1@example.com", "emailOptIn": True})
    notifications.queue_email(
        store,
        settings,
        idempotency_key="e1",
        user_id="u1",
        template="reminder",
        data={"jobTitle": "ML Engineer", "company": "Acme", "deadlineDay": "2026-12-22"},
    )
    notifications.queue_email(
        store,
        settings,
        idempotency_key="e1",
        user_id="u1",
        template="reminder",
        data={"jobTitle": "Changed", "company": "Acme", "deadlineDay": "2026-12-22"},
    )
    assert len(store.list_outbox()) == 1
    result = notifications.drain_outbox(store, settings, now=now_ts())
    assert result["sent"] == 1
    sent = get_stub_email().sent
    assert sent[0]["to"] == "u1@example.com"
    assert "List-Unsubscribe" in sent[0]["headers"]
    assert sent[0]["headers"]["List-Unsubscribe-Post"] == "List-Unsubscribe=One-Click"
    item = store.get_outbox("e1")
    assert item["status"] == "SENT"
    assert "queue" not in item
    assert notifications.drain_outbox(store, settings, now=now_ts())["sent"] == 0


class FailingSender:
    def __init__(self):
        self.calls = 0

    def send(self, *args, **kwargs):
        self.calls += 1
        raise RuntimeError("smtp down")


def test_outbox_retry_backoff_then_fail(store, caplog):
    import logging

    caplog.set_level(logging.INFO, logger="job_search")
    settings = get_settings()
    store.put_user("u1", {"email": "u1@example.com", "emailOptIn": True})
    notifications.queue_email(
        store,
        settings,
        idempotency_key="e2",
        user_id="u1",
        template="reminder",
        data={"jobTitle": "X", "company": "Y", "deadlineDay": "2026-12-22"},
    )
    sender = FailingSender()
    now = now_ts()
    first = notifications.drain_outbox(store, settings, email_sender=sender, now=now)
    assert first["retried"] == 1
    item = store.get_outbox("e2")
    assert item["status"] == "PENDING"
    assert item["attempts"] == 1
    assert item["nextAttemptAt"] == now + 60
    second = notifications.drain_outbox(store, settings, email_sender=sender, now=now + 61)
    assert second["retried"] == 1
    item = store.get_outbox("e2")
    assert item["attempts"] == 2
    assert item["nextAttemptAt"] == now + 61 + 300
    third = notifications.drain_outbox(store, settings, email_sender=sender, now=now + 400)
    assert third["failed"] == 1
    item = store.get_outbox("e2")
    assert item["status"] == "FAILED"
    assert "queue" not in item
    assert sender.calls == 3
    assert '"event": "outbox_failed"' in caplog.text


def test_outbox_cancelled_when_unsubscribed(store):
    settings = get_settings()
    store.put_user("u1", {"email": "u1@example.com", "emailOptIn": False})
    notifications.queue_email(
        store, settings, idempotency_key="e3", user_id="u1", template="reminder", data={}
    )
    result = notifications.drain_outbox(store, settings, now=now_ts())
    assert result["cancelled"] == 1
    assert store.get_outbox("e3")["status"] == "CANCELLED"


def test_outbox_skipped_when_email_disabled(store, monkeypatch):
    settings = get_settings()
    store.put_user("u1", {"email": "u1@example.com", "emailOptIn": True})
    notifications.queue_email(
        store, settings, idempotency_key="e4", user_id="u1", template="reminder", data={}
    )
    monkeypatch.setenv("EMAIL_ENABLED", "false")
    result = notifications.drain_outbox(store, get_settings(), now=now_ts())
    assert result["skipped"] is True
    assert store.get_outbox("e4")["status"] == "PENDING"


def test_cleanup_stuck_runs(store):
    now = now_ts()
    store.put_agent_run("u1", "run1", {"status": "PENDING", "createdAt": now - 300, "updatedAt": now - 300})
    store.put_agent_run("u1", "run2", {"status": "RUNNING", "createdAt": now - 500, "updatedAt": now - 500})
    store.put_agent_run("u1", "run3", {"status": "RUNNING", "createdAt": now - 60, "updatedAt": now - 60})
    count = notifications.cleanup_stuck_runs(store, now)
    assert count == 2
    assert store.get_agent_run("u1", "run1")["status"] == "FAILED"
    assert store.get_agent_run("u1", "run2")["status"] == "FAILED"
    assert store.get_agent_run("u1", "run3")["status"] == "RUNNING"


def test_search_ranking_filters_and_closed_jobs(store):
    settings = get_settings()
    now = now_ts()
    store.put_job(make_job("j-ml", salaryMin=130000, postedAt=now - 3600))
    store.put_job(
        make_job(
            "j-fe",
            title="Frontend Engineer",
            description="React and CSS",
            tags=["react"],
            salaryMin=90000,
            visaSponsorship=False,
            postedAt=now - 3600,
        )
    )
    store.put_job(
        make_job("j-closed", status="CLOSED", postedAt=now - 3600)
    )
    ranked = search_candidates(store, settings, query="machine learning", filters={}, now=now)
    assert ranked[0][0]["jobId"] == "j-ml"
    assert all(job["jobId"] != "j-closed" for job, _ in ranked)
    filtered = search_candidates(
        store,
        settings,
        query="engineer",
        filters={"remote": True, "country": "AU"},
        now=now,
    )
    assert {job["jobId"] for job, _ in filtered} <= {"j-ml", "j-fe"}
    salary = search_candidates(
        store, settings, query="", filters={"minSalary": 125000}, now=now
    )
    assert {job["jobId"] for job, _ in salary} == {"j-ml"}
    visa = search_candidates(
        store, settings, query="", filters={"visa": True}, now=now
    )
    assert {job["jobId"] for job, _ in visa} == {"j-ml"}


def test_search_semantic_uses_knowledge_base(store):
    settings = get_settings()
    now = now_ts()
    kb = get_stub_kb()
    job = make_job(
        "j-sem",
        title="Research Scientist",
        description="machine learning and statistics",
        tags=["ml"],
        postedAt=now - 3600,
    )
    store.put_job(job)
    kb.upsert_document(
        "j-sem",
        "Title: Research Scientist\nDescription: machine learning and statistics",
        {"jobId": "j-sem", "status": "OPEN"},
    )
    ranked = search_candidates(store, settings, query="machine learning", filters={}, now=now)
    assert ranked and ranked[0][0]["jobId"] == "j-sem"


def test_search_alerts_and_next_run(store):
    settings = get_settings()
    now = now_ts()
    store.put_user("u1", {"email": "u1@example.com", "emailOptIn": True})
    store.put_job(make_job("j1", postedAt=now - 100))
    store.put_saved_search(
        "u1",
        "s1",
        {
            "name": "ML",
            "filters": {"q": "machine learning", "remote": True},
            "frequency": "daily",
            "enabled": True,
            "nextRunAt": now - 10,
            "lastRunAt": now - 1000,
            "createdAt": now - 1000,
            "updatedAt": now - 1000,
        },
    )
    result = tasks.task_search_alerts(store, settings, now)
    assert result["queued"] == 1
    outbox = store.list_outbox()
    assert len(outbox) == 1
    assert outbox[0]["template"] == "alert"
    assert outbox[0]["idempotencyKey"].startswith("alert#s1#")
    updated = store.get_saved_search("u1", "s1")
    assert updated["lastRunAt"] == now
    assert updated["nextRunAt"] > now
    assert updated["nextRunAt"] == compute_next_run("daily", now)
    assert tasks.task_search_alerts(store, settings, now + 1)["queued"] == 0


def test_deadline_reminders(store):
    settings = get_settings()
    now = now_ts()
    store.put_user("u1", {"email": "u1@example.com", "emailOptIn": True})
    target_day = (datetime.fromtimestamp(now, tz=SGT) + timedelta(days=3)).strftime("%Y-%m-%d")
    store.put_job(make_job("j1"))
    store.put_application(
        "u1",
        "j1",
        {
            "status": "applied",
            "deadline": now + 3 * 86400,
            "deadlineDay": target_day,
            "updatedAt": now,
        },
    )
    store.put_application(
        "u1", "j2", {"status": "rejected", "deadlineDay": target_day, "updatedAt": now}
    )
    result = tasks.task_deadline_reminders(store, settings, now)
    assert result["queued"] == 1
    outbox = store.list_outbox()
    assert len(outbox) == 1
    assert outbox[0]["template"] == "reminder"
    assert outbox[0]["idempotencyKey"] == f"reminder#u1#j1#{target_day}"


def test_job_maintenance_expires_and_reindexes(store):
    settings = get_settings()
    now = now_ts()
    store.put_job(make_job("j-exp", status="OPEN", deadline=now - 10))
    store.put_job(make_job("j-stale", status="OPEN", deadline=now + 99999))
    result = tasks.task_job_maintenance(store, settings, now)
    assert result["expired"] == 1
    assert store.get_job("j-exp")["status"] == "EXPIRED"
    assert store.get_job("j-stale")["kbSyncedAt"] is not None
    kb = get_stub_kb()
    assert "j-stale" in kb.documents
    assert "j-exp" not in kb.documents


def test_weekly_digest(store):
    settings = get_settings()
    now = now_ts()
    store.put_user("u1", {"email": "u1@example.com", "emailOptIn": True})
    store.put_job(make_job("j1", postedAt=now - 3600))
    store.put_saved_search(
        "u1",
        "s1",
        {
            "name": "ML weekly",
            "filters": {"q": "machine learning"},
            "frequency": "weekly",
            "enabled": True,
            "nextRunAt": compute_next_run("weekly", now),
            "createdAt": now,
            "updatedAt": now,
        },
    )
    result = tasks.task_weekly_digest(store, settings, now)
    assert result["queued"] == 1
    item = store.list_outbox()[0]
    assert item["template"] == "digest"
    assert item["data"]["jobs"]
    assert item["data"]["summary"]


def test_outbox_drain_task_sends(store):
    settings = get_settings()
    now = now_ts()
    store.put_user("u1", {"email": "u1@example.com", "emailOptIn": True})
    notifications.queue_email(
        store,
        settings,
        idempotency_key="d1",
        user_id="u1",
        template="reminder",
        data={"jobTitle": "X", "company": "Y", "deadlineDay": "2026-12-22"},
    )
    result = tasks.task_outbox_drain(store, settings, now)
    assert result["sent"] == 1
    assert len(get_stub_email().sent) == 1
    assert result["stuckRunsFailed"] == 0


def test_worker_handler_dispatches_task(store):
    from app import worker

    settings = get_settings()
    store.put_user("u1", {"email": "u1@example.com", "emailOptIn": True})
    notifications.queue_email(
        store,
        settings,
        idempotency_key="w1",
        user_id="u1",
        template="reminder",
        data={"jobTitle": "X", "company": "Y", "deadlineDay": "2026-12-22"},
    )
    result = worker.handler({"task": "outbox_drain"})
    assert result["sent"] == 1
    assert len(get_stub_email().sent) == 1
