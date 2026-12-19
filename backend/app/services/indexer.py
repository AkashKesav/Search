import hashlib
import json
import time

from ..clients import get_kb_client

SEARCHABLE_FIELDS = (
    "title",
    "company",
    "location",
    "country",
    "remote",
    "seniority",
    "visaSponsorship",
    "salaryMin",
    "salaryMax",
    "deadline",
    "tags",
    "description",
    "url",
)


def job_kb_hash(job: dict) -> str:
    payload = {field: job.get(field) for field in SEARCHABLE_FIELDS}
    raw = json.dumps(payload, sort_keys=True, default=str).encode()
    return hashlib.sha256(raw).hexdigest()


def build_document(job: dict) -> tuple[str, dict]:
    text = "\n".join(
        [
            f"Title: {job.get('title', '')}",
            f"Company: {job.get('company', '')}",
            f"Location: {job.get('location', '')}",
            f"Country: {job.get('country', '')}",
            f"Seniority: {job.get('seniority', '')}",
            f"Description: {job.get('description', '')}",
        ]
    )
    metadata = {
        "jobId": job["jobId"],
        "status": job.get("status", "OPEN"),
        "remote": bool(job.get("remote")),
        "seniority": job.get("seniority", ""),
        "visaSponsorship": bool(job.get("visaSponsorship")),
        "country": job.get("country", ""),
        "salaryMin": int(job.get("salaryMin") or 0),
        "deadlineEpoch": int(job.get("deadline") or 0),
        "postedEpoch": int(job.get("postedAt") or 0),
    }
    return text, metadata


def apply_job_change(
    store,
    job_id: str,
    old_job: dict | None,
    new_job: dict | None,
    now: int | None = None,
) -> dict:
    kb = get_kb_client()
    now = now or int(time.time())
    if new_job is None:
        kb.delete_document(job_id)
        if old_job is not None:
            stale = dict(old_job)
            removed = stale.pop("kbSyncedAt", None)
            if removed is not None:
                store.put_job(stale)
        return {"jobId": job_id, "action": "delete"}
    new_open = new_job.get("status") == "OPEN"
    old_open = bool(old_job) and old_job.get("status") == "OPEN"
    new_hash = job_kb_hash(new_job)
    old_hash = old_job.get("kbHash") if old_job else None
    if not new_open:
        if (
            old_job is not None
            and old_job.get("status") == new_job.get("status")
            and old_job.get("kbHash") == new_hash
            and "kbSyncedAt" not in new_job
        ):
            return {"jobId": job_id, "action": "skip"}
        kb.delete_document(job_id)
        updated = dict(new_job)
        updated["kbHash"] = new_hash
        updated.pop("kbSyncedAt", None)
        if old_job is None or old_job.get("kbHash") != new_hash or "kbSyncedAt" in old_job:
            store.put_job(updated)
        return {"jobId": job_id, "action": "delete"}
    if old_open and old_hash == new_hash:
        return {"jobId": job_id, "action": "skip"}
    text, metadata = build_document(new_job)
    kb.upsert_document(job_id, text, metadata)
    updated = dict(new_job)
    updated["kbHash"] = new_hash
    updated["kbSyncedAt"] = now
    store.put_job(updated)
    action = "reindex" if old_open else "add"
    return {"jobId": job_id, "action": action}


def deserialize_image(image: dict) -> dict:
    from boto3.dynamodb.types import TypeDeserializer

    deserializer = TypeDeserializer()
    return {key: deserializer.deserialize(value) for key, value in image.items()}


def handle_stream_event(event: dict, store) -> list[dict]:
    from ..timeutil import now_ts

    results = []
    now = now_ts()
    for record in event.get("Records", []):
        event_name = record.get("eventName")
        stream_data = record.get("dynamodb") or {}
        old_job = (
            deserialize_image(stream_data["OldImage"]) if stream_data.get("OldImage") else None
        )
        new_job = (
            deserialize_image(stream_data["NewImage"]) if stream_data.get("NewImage") else None
        )
        job_id = None
        if new_job is not None:
            job_id = new_job.get("jobId")
        if job_id is None and old_job is not None:
            job_id = old_job.get("jobId")
        if job_id is None and stream_data.get("Keys"):
            job_id = deserialize_image(stream_data["Keys"]).get("jobId")
        if not job_id:
            continue
        if event_name == "REMOVE":
            new_job = None
        results.append(apply_job_change(store, job_id, old_job, new_job, now))
    return results
