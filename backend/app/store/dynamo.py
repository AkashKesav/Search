import boto3
from boto3.dynamodb.conditions import Attr, Key
from botocore.exceptions import ClientError

from ..config import Settings


def _is_conditional_failure(exc: ClientError) -> bool:
    return exc.response.get("Error", {}).get("Code") == "ConditionalCheckFailedException"


class DynamoStore:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        resource = boto3.resource("dynamodb", region_name=settings.aws_region)
        self.users = resource.Table(settings.users_table)
        self.jobs = resource.Table(settings.jobs_table)
        self.applications = resource.Table(settings.applications_table)
        self.saved_searches = resource.Table(settings.saved_searches_table)
        self.agent_runs = resource.Table(settings.agent_runs_table)
        self.outbox = resource.Table(settings.outbox_table)

    @staticmethod
    def _query_all(table, **kwargs) -> list[dict]:
        items: list[dict] = []
        resp = table.query(**kwargs)
        items.extend(resp.get("Items", []))
        while resp.get("LastEvaluatedKey"):
            resp = table.query(ExclusiveStartKey=resp["LastEvaluatedKey"], **kwargs)
            items.extend(resp.get("Items", []))
        return items

    @staticmethod
    def _scan_all(table, **kwargs) -> list[dict]:
        items: list[dict] = []
        resp = table.scan(**kwargs)
        items.extend(resp.get("Items", []))
        while resp.get("LastEvaluatedKey"):
            resp = table.scan(ExclusiveStartKey=resp["LastEvaluatedKey"], **kwargs)
            items.extend(resp.get("Items", []))
        return items

    def get_user(self, user_id: str) -> dict | None:
        return self.users.get_item(Key={"userId": user_id}).get("Item")

    def put_user(self, user_id: str, data: dict) -> None:
        item = dict(data)
        item["userId"] = user_id
        self.users.put_item(Item=item)

    def delete_user(self, user_id: str) -> None:
        self.users.delete_item(Key={"userId": user_id})

    def get_job(self, job_id: str) -> dict | None:
        return self.jobs.get_item(Key={"jobId": job_id}).get("Item")

    def put_job(self, job: dict) -> None:
        self.jobs.put_item(Item=job)

    def delete_job(self, job_id: str) -> None:
        self.jobs.delete_item(Key={"jobId": job_id})

    def query_jobs_by_status(self, status: str) -> list[dict]:
        return self._query_all(
            self.jobs,
            IndexName="openJobs",
            KeyConditionExpression=Key("status").eq(status),
            ScanIndexForward=False,
        )

    def scan_jobs(self) -> list[dict]:
        return self._scan_all(self.jobs)

    def list_applications(self, user_id: str, status: str | None = None) -> list[dict]:
        items = self._query_all(
            self.applications,
            KeyConditionExpression=Key("userId").eq(user_id),
        )
        if status is not None:
            items = [i for i in items if i.get("status") == status]
        return items

    def get_application(self, user_id: str, job_id: str) -> dict | None:
        return self.applications.get_item(
            Key={"userId": user_id, "jobId": job_id}
        ).get("Item")

    def put_application(self, user_id: str, job_id: str, item: dict) -> None:
        value = dict(item)
        value["userId"] = user_id
        value["jobId"] = job_id
        self.applications.put_item(Item=value)

    def delete_application(self, user_id: str, job_id: str) -> None:
        self.applications.delete_item(Key={"userId": user_id, "jobId": job_id})

    def applications_by_deadline_day(self, day: str) -> list[dict]:
        return self._query_all(
            self.applications,
            IndexName="byDeadline",
            KeyConditionExpression=Key("deadlineDay").eq(day),
        )

    def delete_user_applications(self, user_id: str) -> None:
        items = self._query_all(
            self.applications,
            KeyConditionExpression=Key("userId").eq(user_id),
            ProjectionExpression="userId, jobId",
        )
        for item in items:
            self.applications.delete_item(
                Key={"userId": item["userId"], "jobId": item["jobId"]}
            )

    def list_saved_searches(self, user_id: str) -> list[dict]:
        return self._query_all(
            self.saved_searches,
            KeyConditionExpression=Key("userId").eq(user_id),
        )

    def get_saved_search(self, user_id: str, search_id: str) -> dict | None:
        return self.saved_searches.get_item(
            Key={"userId": user_id, "searchId": search_id}
        ).get("Item")

    def put_saved_search(self, user_id: str, search_id: str, item: dict) -> None:
        value = dict(item)
        value["userId"] = user_id
        value["searchId"] = search_id
        self.saved_searches.put_item(Item=value)

    def delete_saved_search(self, user_id: str, search_id: str) -> None:
        self.saved_searches.delete_item(Key={"userId": user_id, "searchId": search_id})

    def query_due_searches(self, frequency: str, now: int) -> list[dict]:
        return self._query_all(
            self.saved_searches,
            IndexName="dueSearches",
            KeyConditionExpression=Key("frequency").eq(frequency)
            & Key("nextRunAt").lte(now),
        )

    def delete_user_saved_searches(self, user_id: str) -> None:
        items = self._query_all(
            self.saved_searches,
            KeyConditionExpression=Key("userId").eq(user_id),
            ProjectionExpression="userId, searchId",
        )
        for item in items:
            self.saved_searches.delete_item(
                Key={"userId": item["userId"], "searchId": item["searchId"]}
            )

    def put_agent_run(self, user_id: str, run_id: str, item: dict) -> None:
        value = dict(item)
        value["userId"] = user_id
        value["runId"] = run_id
        self.agent_runs.put_item(Item=value)

    def get_agent_run(self, user_id: str, run_id: str) -> dict | None:
        return self.agent_runs.get_item(
            Key={"userId": user_id, "runId": run_id}
        ).get("Item")

    def list_agent_runs(self, user_id: str) -> list[dict]:
        items = self._query_all(
            self.agent_runs,
            KeyConditionExpression=Key("userId").eq(user_id),
        )
        return [
            i
            for i in items
            if not str(i.get("runId", "")).startswith(("QUOTA#", "REQ#"))
        ]

    def delete_user_agent_runs(self, user_id: str) -> None:
        items = self._query_all(
            self.agent_runs,
            KeyConditionExpression=Key("userId").eq(user_id),
            ProjectionExpression="userId, runId",
        )
        for item in items:
            self.agent_runs.delete_item(
                Key={"userId": item["userId"], "runId": item["runId"]}
            )

    def claim_agent_run(self, user_id: str, run_id: str, now: int) -> bool:
        try:
            self.agent_runs.update_item(
                Key={"userId": user_id, "runId": run_id},
                UpdateExpression="SET #s = :running, updatedAt = :now",
                ConditionExpression="#s = :pending",
                ExpressionAttributeNames={"#s": "status"},
                ExpressionAttributeValues={
                    ":running": "RUNNING",
                    ":pending": "PENDING",
                    ":now": now,
                },
            )
            return True
        except ClientError as exc:
            if _is_conditional_failure(exc):
                return False
            raise

    def increment_quota(
        self, counter_id: str, date_key: str, limit: int, ttl: int
    ) -> tuple[bool, int]:
        key = {"userId": counter_id, "runId": f"QUOTA#{date_key}"}
        try:
            resp = self.agent_runs.update_item(
                Key=key,
                UpdateExpression="ADD #c :one SET expiresAt = :exp",
                ConditionExpression="attribute_not_exists(#c) OR #c < :limit",
                ExpressionAttributeNames={"#c": "count"},
                ExpressionAttributeValues={
                    ":one": 1,
                    ":limit": limit,
                    ":exp": ttl,
                },
                ReturnValues="UPDATED_NEW",
            )
            return True, int(resp.get("Attributes", {}).get("count", 0))
        except ClientError as exc:
            if _is_conditional_failure(exc):
                item = self.agent_runs.get_item(Key=key).get("Item", {})
                return False, int(item.get("count", limit))
            raise

    def claim_request_guard(
        self, user_id: str, request_id: str, run_id: str, ttl: int
    ) -> bool:
        try:
            self.agent_runs.put_item(
                Item={
                    "userId": user_id,
                    "runId": f"REQ#{request_id}",
                    "targetRunId": run_id,
                    "expiresAt": ttl,
                },
                ConditionExpression="attribute_not_exists(runId)",
            )
            return True
        except ClientError as exc:
            if _is_conditional_failure(exc):
                return False
            raise

    def get_request_guard(self, user_id: str, request_id: str) -> str | None:
        item = self.agent_runs.get_item(
            Key={"userId": user_id, "runId": f"REQ#{request_id}"}
        ).get("Item")
        return item.get("targetRunId") if item else None

    def list_runs_for_cleanup(self) -> list[dict]:
        return self._scan_all(
            self.agent_runs,
            FilterExpression="#s = :pending OR #s = :running",
            ExpressionAttributeNames={"#s": "status"},
            ExpressionAttributeValues={":pending": "PENDING", ":running": "RUNNING"},
        )

    def put_outbox(self, item: dict) -> None:
        try:
            self.outbox.put_item(
                Item=item,
                ConditionExpression="attribute_not_exists(idempotencyKey)",
            )
        except ClientError as exc:
            if not _is_conditional_failure(exc):
                raise

    def get_outbox(self, key: str) -> dict | None:
        return self.outbox.get_item(Key={"idempotencyKey": key}).get("Item")

    def pending_outbox(self, queue: str, now: int, limit: int) -> list[dict]:
        items = self._query_all(
            self.outbox,
            IndexName="pending",
            KeyConditionExpression=Key("queue").eq(queue) & Key("nextAttemptAt").lte(now),
            FilterExpression="#s = :pending",
            ExpressionAttributeNames={"#s": "status"},
            ExpressionAttributeValues={":pending": "PENDING"},
        )
        items.sort(key=lambda i: int(i.get("nextAttemptAt", 0)))
        return items[:limit]

    def claim_outbox(self, key: str, now: int) -> bool:
        try:
            self.outbox.update_item(
                Key={"idempotencyKey": key},
                UpdateExpression="SET #s = :sending, claimedAt = :now",
                ConditionExpression="#s = :pending",
                ExpressionAttributeNames={"#s": "status"},
                ExpressionAttributeValues={
                    ":sending": "SENDING",
                    ":pending": "PENDING",
                    ":now": now,
                },
            )
            return True
        except ClientError as exc:
            if _is_conditional_failure(exc):
                return False
            raise

    def finish_outbox(
        self,
        key: str,
        status: str,
        attempts: int,
        last_error: str | None,
        next_attempt_at: int | None,
    ) -> None:
        names = {"#s": "status"}
        values: dict = {":st": status, ":a": attempts}
        expression = "SET #s = :st, attempts = :a"
        if last_error:
            names["#e"] = "lastError"
            values[":e"] = last_error
            expression += ", #e = :e"
        if next_attempt_at is None:
            expression += " REMOVE queue, nextAttemptAt"
        else:
            values[":n"] = next_attempt_at
            expression += ", nextAttemptAt = :n"
        self.outbox.update_item(
            Key={"idempotencyKey": key},
            UpdateExpression=expression,
            ExpressionAttributeNames=names,
            ExpressionAttributeValues=values,
        )

    def retry_outbox(self, key: str, now: int) -> bool:
        item = self.get_outbox(key)
        if not item:
            return False
        queue_name = item.get("queueName", "default")
        self.outbox.update_item(
            Key={"idempotencyKey": key},
            UpdateExpression=(
                "SET #s = :pending, attempts = :zero, queue = :q, nextAttemptAt = :now "
                "REMOVE lastError"
            ),
            ExpressionAttributeNames={"#s": "status"},
            ExpressionAttributeValues={
                ":pending": "PENDING",
                ":zero": 0,
                ":q": queue_name,
                ":now": now,
            },
        )
        return True

    def list_outbox(self) -> list[dict]:
        return self._scan_all(self.outbox)

    def delete_user_outbox(self, user_id: str) -> None:
        items = self._scan_all(
            self.outbox,
            FilterExpression=Attr("userId").eq(user_id),
            ProjectionExpression="idempotencyKey",
        )
        for item in items:
            self.outbox.delete_item(Key={"idempotencyKey": item["idempotencyKey"]})
