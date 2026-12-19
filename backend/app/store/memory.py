import copy
import threading


class MemoryStore:
    def __init__(self) -> None:
        self._lock = threading.RLock()
        self.users: dict[str, dict] = {}
        self.jobs: dict[str, dict] = {}
        self.applications: dict[tuple[str, str], dict] = {}
        self.saved_searches: dict[tuple[str, str], dict] = {}
        self.runs: dict[tuple[str, str], dict] = {}
        self.counters: dict[tuple[str, str], int] = {}
        self.request_guards: dict[tuple[str, str], str] = {}
        self.outbox: dict[str, dict] = {}

    def reset(self) -> None:
        with self._lock:
            self.__init__()

    def get_user(self, user_id: str) -> dict | None:
        with self._lock:
            item = self.users.get(user_id)
            return copy.deepcopy(item) if item else None

    def put_user(self, user_id: str, data: dict) -> None:
        with self._lock:
            item = copy.deepcopy(data)
            item["userId"] = user_id
            self.users[user_id] = item

    def delete_user(self, user_id: str) -> None:
        with self._lock:
            self.users.pop(user_id, None)

    def get_job(self, job_id: str) -> dict | None:
        with self._lock:
            item = self.jobs.get(job_id)
            return copy.deepcopy(item) if item else None

    def put_job(self, job: dict) -> None:
        with self._lock:
            self.jobs[job["jobId"]] = copy.deepcopy(job)

    def delete_job(self, job_id: str) -> None:
        with self._lock:
            self.jobs.pop(job_id, None)

    def query_jobs_by_status(self, status: str) -> list[dict]:
        with self._lock:
            items = [copy.deepcopy(j) for j in self.jobs.values() if j.get("status") == status]
        return sorted(items, key=lambda j: j.get("postedAt", 0), reverse=True)

    def scan_jobs(self) -> list[dict]:
        with self._lock:
            return [copy.deepcopy(j) for j in self.jobs.values()]

    def list_applications(self, user_id: str, status: str | None = None) -> list[dict]:
        with self._lock:
            items = [
                copy.deepcopy(v)
                for (uid, _), v in self.applications.items()
                if uid == user_id and (status is None or v.get("status") == status)
            ]
        return items

    def get_application(self, user_id: str, job_id: str) -> dict | None:
        with self._lock:
            item = self.applications.get((user_id, job_id))
            return copy.deepcopy(item) if item else None

    def put_application(self, user_id: str, job_id: str, item: dict) -> None:
        with self._lock:
            value = copy.deepcopy(item)
            value["userId"] = user_id
            value["jobId"] = job_id
            self.applications[(user_id, job_id)] = value

    def delete_application(self, user_id: str, job_id: str) -> None:
        with self._lock:
            self.applications.pop((user_id, job_id), None)

    def applications_by_deadline_day(self, day: str) -> list[dict]:
        with self._lock:
            return [
                copy.deepcopy(v)
                for v in self.applications.values()
                if v.get("deadlineDay") == day
            ]

    def delete_user_applications(self, user_id: str) -> None:
        with self._lock:
            keys = [k for k in self.applications if k[0] == user_id]
            for key in keys:
                del self.applications[key]

    def list_saved_searches(self, user_id: str) -> list[dict]:
        with self._lock:
            return [
                copy.deepcopy(v)
                for (uid, _), v in self.saved_searches.items()
                if uid == user_id
            ]

    def get_saved_search(self, user_id: str, search_id: str) -> dict | None:
        with self._lock:
            item = self.saved_searches.get((user_id, search_id))
            return copy.deepcopy(item) if item else None

    def put_saved_search(self, user_id: str, search_id: str, item: dict) -> None:
        with self._lock:
            value = copy.deepcopy(item)
            value["userId"] = user_id
            value["searchId"] = search_id
            self.saved_searches[(user_id, search_id)] = value

    def delete_saved_search(self, user_id: str, search_id: str) -> None:
        with self._lock:
            self.saved_searches.pop((user_id, search_id), None)

    def query_due_searches(self, frequency: str, now: int) -> list[dict]:
        with self._lock:
            items = [
                copy.deepcopy(v)
                for v in self.saved_searches.values()
                if v.get("frequency") == frequency
                and v.get("nextRunAt") is not None
                and int(v["nextRunAt"]) <= now
            ]
        return sorted(items, key=lambda s: s.get("nextRunAt", 0))

    def delete_user_saved_searches(self, user_id: str) -> None:
        with self._lock:
            keys = [k for k in self.saved_searches if k[0] == user_id]
            for key in keys:
                del self.saved_searches[key]

    def put_agent_run(self, user_id: str, run_id: str, item: dict) -> None:
        with self._lock:
            value = copy.deepcopy(item)
            value["userId"] = user_id
            value["runId"] = run_id
            self.runs[(user_id, run_id)] = value

    def get_agent_run(self, user_id: str, run_id: str) -> dict | None:
        with self._lock:
            item = self.runs.get((user_id, run_id))
            return copy.deepcopy(item) if item else None

    def list_agent_runs(self, user_id: str) -> list[dict]:
        with self._lock:
            return [
                copy.deepcopy(v)
                for (uid, _), v in self.runs.items()
                if uid == user_id
            ]

    def delete_user_agent_runs(self, user_id: str) -> None:
        with self._lock:
            keys = [k for k in self.runs if k[0] == user_id]
            for key in keys:
                del self.runs[key]
            counter_keys = [k for k in self.counters if k[0] == user_id]
            for key in counter_keys:
                del self.counters[key]
            guard_keys = [k for k in self.request_guards if k[0] == user_id]
            for key in guard_keys:
                del self.request_guards[key]

    def claim_agent_run(self, user_id: str, run_id: str, now: int) -> bool:
        with self._lock:
            item = self.runs.get((user_id, run_id))
            if not item or item.get("status") != "PENDING":
                return False
            item["status"] = "RUNNING"
            item["updatedAt"] = now
            return True

    def increment_quota(self, counter_id: str, date_key: str, limit: int, ttl: int) -> tuple[bool, int]:
        with self._lock:
            key = (counter_id, date_key)
            current = self.counters.get(key, 0)
            if current >= limit:
                return False, current
            current += 1
            self.counters[key] = current
            return True, current

    def claim_request_guard(self, user_id: str, request_id: str, run_id: str, ttl: int) -> bool:
        with self._lock:
            key = (user_id, f"REQ#{request_id}")
            if key in self.request_guards:
                return False
            self.request_guards[key] = run_id
            return True

    def get_request_guard(self, user_id: str, request_id: str) -> str | None:
        with self._lock:
            return self.request_guards.get((user_id, f"REQ#{request_id}"))

    def list_runs_for_cleanup(self) -> list[dict]:
        with self._lock:
            return [
                copy.deepcopy(v)
                for v in self.runs.values()
                if v.get("status") in {"PENDING", "RUNNING"}
            ]

    def put_outbox(self, item: dict) -> None:
        with self._lock:
            key = item["idempotencyKey"]
            if key not in self.outbox:
                self.outbox[key] = copy.deepcopy(item)

    def get_outbox(self, key: str) -> dict | None:
        with self._lock:
            item = self.outbox.get(key)
            return copy.deepcopy(item) if item else None

    def pending_outbox(self, queue: str, now: int, limit: int) -> list[dict]:
        with self._lock:
            items = [
                copy.deepcopy(v)
                for v in self.outbox.values()
                if v.get("status") == "PENDING"
                and v.get("queue") == queue
                and int(v.get("nextAttemptAt", 0)) <= now
            ]
        return sorted(items, key=lambda i: i.get("nextAttemptAt", 0))[:limit]

    def claim_outbox(self, key: str, now: int) -> bool:
        with self._lock:
            item = self.outbox.get(key)
            if not item or item.get("status") != "PENDING":
                return False
            item["status"] = "SENDING"
            item["claimedAt"] = now
            return True

    def finish_outbox(
        self,
        key: str,
        status: str,
        attempts: int,
        last_error: str | None,
        next_attempt_at: int | None,
    ) -> None:
        with self._lock:
            item = self.outbox.get(key)
            if not item:
                return
            item["status"] = status
            item["attempts"] = attempts
            if last_error:
                item["lastError"] = last_error
            if next_attempt_at is None:
                item.pop("queue", None)
                item.pop("nextAttemptAt", None)
            else:
                item["nextAttemptAt"] = next_attempt_at

    def retry_outbox(self, key: str, now: int) -> bool:
        with self._lock:
            item = self.outbox.get(key)
            if not item:
                return False
            item["status"] = "PENDING"
            item["attempts"] = 0
            item["queue"] = item.get("queueName", "default")
            item["nextAttemptAt"] = now
            item.pop("lastError", None)
            return True

    def list_outbox(self) -> list[dict]:
        with self._lock:
            return [copy.deepcopy(v) for v in self.outbox.values()]

    def delete_user_outbox(self, user_id: str) -> None:
        with self._lock:
            keys = [k for k, v in self.outbox.items() if v.get("userId") == user_id]
            for key in keys:
                del self.outbox[key]
