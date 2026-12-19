import re
import time

from ..clients import get_kb_client
from ..config import Settings

TOKEN_RE = re.compile(r"[a-z0-9+#.]+")


def tokens(text: str) -> list[str]:
    return TOKEN_RE.findall((text or "").lower())


def job_text(job: dict) -> str:
    parts = [
        job.get("title", ""),
        job.get("company", ""),
        job.get("location", ""),
        job.get("country", ""),
        job.get("seniority", ""),
        " ".join(job.get("tags") or []),
        job.get("description", ""),
    ]
    return " ".join(str(p) for p in parts if p).lower()


def keyword_score(job: dict, query: str) -> float:
    query_tokens = set(tokens(query))
    if not query_tokens:
        return 0.0
    title = " ".join(
        tokens(
            f"{job.get('title', '')} {job.get('company', '')} "
            f"{' '.join(job.get('tags') or [])}"
        )
    )
    full = job_text(job)
    total = 0.0
    for token in query_tokens:
        if token in title:
            total += 1.0
        elif token in full:
            total += 0.5
    return min(1.0, total / len(query_tokens))


def recency_score(job: dict, now: int) -> float:
    posted = int(job.get("postedAt") or 0)
    age_days = max(0.0, (now - posted) / 86400.0)
    return max(0.0, 1.0 - age_days / 90.0)


def matches_filters(job: dict, filters: dict) -> bool:
    if job.get("status") != "OPEN":
        return False
    if filters.get("remote") is not None and bool(job.get("remote")) != bool(filters["remote"]):
        return False
    if filters.get("seniority"):
        if str(job.get("seniority", "")).lower() != str(filters["seniority"]).lower():
            return False
    if filters.get("visa") is not None:
        if bool(job.get("visaSponsorship")) != bool(filters["visa"]):
            return False
    if filters.get("country"):
        if str(job.get("country", "")).lower() != str(filters["country"]).lower():
            return False
    if filters.get("minSalary") is not None:
        if int(job.get("salaryMin") or 0) < int(filters["minSalary"]):
            return False
    if filters.get("deadlineBefore") is not None:
        deadline = job.get("deadline")
        if deadline is None or int(deadline) > int(filters["deadlineBefore"]):
            return False
    if filters.get("tags"):
        job_tags = {str(t).lower() for t in (job.get("tags") or [])}
        wanted = {str(t).lower() for t in filters["tags"]}
        if not (job_tags & wanted):
            return False
    if filters.get("postedAfter") is not None:
        if int(job.get("postedAt") or 0) <= int(filters["postedAfter"]):
            return False
    return True


def kb_filter(filters: dict) -> dict | None:
    clauses: list[dict] = [{"equals": {"key": "status", "value": "OPEN"}}]
    if filters.get("remote") is not None:
        clauses.append({"equals": {"key": "remote", "value": bool(filters["remote"])}})
    if filters.get("seniority"):
        clauses.append({"equals": {"key": "seniority", "value": str(filters["seniority"])}})
    if filters.get("visa") is not None:
        clauses.append(
            {"equals": {"key": "visaSponsorship", "value": bool(filters["visa"])}}
        )
    if filters.get("country"):
        clauses.append({"equals": {"key": "country", "value": str(filters["country"])}})
    if filters.get("minSalary") is not None:
        clauses.append(
            {
                "greaterThanEquals": {
                    "key": "salaryMin",
                    "value": int(filters["minSalary"]),
                }
            }
        )
    if filters.get("deadlineBefore") is not None:
        clauses.append(
            {
                "lessThanEquals": {
                    "key": "deadlineEpoch",
                    "value": int(filters["deadlineBefore"]),
                }
            }
        )
    if filters.get("postedAfter") is not None:
        clauses.append(
            {
                "greaterThan": {
                    "key": "postedEpoch",
                    "value": int(filters["postedAfter"]),
                }
            }
        )
    if len(clauses) == 1:
        return clauses[0]
    return {"andAll": clauses}


def search_candidates(
    store,
    settings: Settings,
    query: str = "",
    filters: dict | None = None,
    now: int | None = None,
) -> list[tuple[dict, float]]:
    filters = filters or {}
    now = now or int(time.time())
    semantic_results: list[tuple[dict, float]] = []
    if query:
        try:
            kb = get_kb_client(settings)
            chunks = kb.retrieve(query, kb_filter(filters), limit=50)
        except Exception:
            chunks = []
        best: dict[str, float] = {}
        for chunk in chunks or []:
            metadata = chunk.get("metadata") or {}
            job_id = metadata.get("jobId") or metadata.get("job_id")
            if not job_id:
                location = chunk.get("location") or {}
                custom = location.get("customDocumentLocation") or {}
                job_id = custom.get("id")
            if not job_id:
                continue
            score = float(chunk.get("score") or 0.0)
            if job_id not in best or score > best[job_id]:
                best[job_id] = score
        for job_id, semantic in best.items():
            job = store.get_job(job_id)
            if not job or not matches_filters(job, filters):
                continue
            final = (
                0.7 * min(1.0, max(0.0, semantic))
                + 0.2 * keyword_score(job, query)
                + 0.1 * recency_score(job, now)
            )
            semantic_results.append((job, final))
    if semantic_results:
        ranked = semantic_results
    else:
        ranked = []
        for job in store.query_jobs_by_status("OPEN"):
            if not matches_filters(job, filters):
                continue
            if query:
                score = 0.8 * keyword_score(job, query) + 0.2 * recency_score(job, now)
            else:
                score = recency_score(job, now)
            ranked.append((job, score))
    ranked.sort(
        key=lambda pair: (
            pair[1],
            int(pair[0].get("postedAt") or 0),
            pair[0].get("jobId", ""),
        ),
        reverse=True,
    )
    return ranked
