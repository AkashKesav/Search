import boto3
import pytest
from moto import mock_aws

from app.config import clear_ssm_cache, get_settings
from app.store.dynamo import DynamoStore


def _create_tables(client) -> None:
    client.create_table(
        TableName="job-search-users",
        KeySchema=[{"AttributeName": "userId", "KeyType": "HASH"}],
        AttributeDefinitions=[{"AttributeName": "userId", "AttributeType": "S"}],
        BillingMode="PAY_PER_REQUEST",
    )
    client.create_table(
        TableName="job-search-jobs",
        KeySchema=[{"AttributeName": "jobId", "KeyType": "HASH"}],
        AttributeDefinitions=[
            {"AttributeName": "jobId", "AttributeType": "S"},
            {"AttributeName": "status", "AttributeType": "S"},
            {"AttributeName": "postedAt", "AttributeType": "N"},
        ],
        GlobalSecondaryIndexes=[
            {
                "IndexName": "openJobs",
                "KeySchema": [
                    {"AttributeName": "status", "KeyType": "HASH"},
                    {"AttributeName": "postedAt", "KeyType": "RANGE"},
                ],
                "Projection": {"ProjectionType": "ALL"},
            }
        ],
        BillingMode="PAY_PER_REQUEST",
    )
    client.create_table(
        TableName="job-search-applications",
        KeySchema=[
            {"AttributeName": "userId", "KeyType": "HASH"},
            {"AttributeName": "jobId", "KeyType": "RANGE"},
        ],
        AttributeDefinitions=[
            {"AttributeName": "userId", "AttributeType": "S"},
            {"AttributeName": "jobId", "AttributeType": "S"},
            {"AttributeName": "deadlineDay", "AttributeType": "S"},
        ],
        GlobalSecondaryIndexes=[
            {
                "IndexName": "byDeadline",
                "KeySchema": [{"AttributeName": "deadlineDay", "KeyType": "HASH"}],
                "Projection": {"ProjectionType": "ALL"},
            }
        ],
        BillingMode="PAY_PER_REQUEST",
    )
    client.create_table(
        TableName="job-search-saved-searches",
        KeySchema=[
            {"AttributeName": "userId", "KeyType": "HASH"},
            {"AttributeName": "searchId", "KeyType": "RANGE"},
        ],
        AttributeDefinitions=[
            {"AttributeName": "userId", "AttributeType": "S"},
            {"AttributeName": "searchId", "AttributeType": "S"},
            {"AttributeName": "frequency", "AttributeType": "S"},
            {"AttributeName": "nextRunAt", "AttributeType": "N"},
        ],
        GlobalSecondaryIndexes=[
            {
                "IndexName": "dueSearches",
                "KeySchema": [
                    {"AttributeName": "frequency", "KeyType": "HASH"},
                    {"AttributeName": "nextRunAt", "KeyType": "RANGE"},
                ],
                "Projection": {"ProjectionType": "ALL"},
            }
        ],
        BillingMode="PAY_PER_REQUEST",
    )
    client.create_table(
        TableName="job-search-agent-runs",
        KeySchema=[
            {"AttributeName": "userId", "KeyType": "HASH"},
            {"AttributeName": "runId", "KeyType": "RANGE"},
        ],
        AttributeDefinitions=[
            {"AttributeName": "userId", "AttributeType": "S"},
            {"AttributeName": "runId", "AttributeType": "S"},
        ],
        BillingMode="PAY_PER_REQUEST",
    )
    client.create_table(
        TableName="job-search-outbox",
        KeySchema=[{"AttributeName": "idempotencyKey", "KeyType": "HASH"}],
        AttributeDefinitions=[
            {"AttributeName": "idempotencyKey", "AttributeType": "S"},
            {"AttributeName": "queue", "AttributeType": "S"},
            {"AttributeName": "nextAttemptAt", "AttributeType": "N"},
        ],
        GlobalSecondaryIndexes=[
            {
                "IndexName": "pending",
                "KeySchema": [
                    {"AttributeName": "queue", "KeyType": "HASH"},
                    {"AttributeName": "nextAttemptAt", "KeyType": "RANGE"},
                ],
                "Projection": {"ProjectionType": "ALL"},
            }
        ],
        BillingMode="PAY_PER_REQUEST",
    )


@pytest.fixture()
def dynamo(monkeypatch):
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "testing")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "testing")
    monkeypatch.setenv("AWS_SECURITY_TOKEN", "testing")
    monkeypatch.setenv("AWS_SESSION_TOKEN", "testing")
    monkeypatch.setenv("AWS_DEFAULT_REGION", "ap-southeast-2")
    monkeypatch.setenv("AWS_REGION", "ap-southeast-2")
    monkeypatch.setenv("STORE_MODE", "dynamodb")
    monkeypatch.setenv("USERS_TABLE", "job-search-users")
    monkeypatch.setenv("JOBS_TABLE", "job-search-jobs")
    monkeypatch.setenv("APPLICATIONS_TABLE", "job-search-applications")
    monkeypatch.setenv("SAVED_SEARCHES_TABLE", "job-search-saved-searches")
    monkeypatch.setenv("AGENT_RUNS_TABLE", "job-search-agent-runs")
    monkeypatch.setenv("OUTBOX_TABLE", "job-search-outbox")
    monkeypatch.setenv("UNSUBSCRIBE_SIGNING_KEY", "test-secret")
    clear_ssm_cache()
    with mock_aws():
        client = boto3.client("dynamodb", region_name="ap-southeast-2")
        _create_tables(client)
        yield DynamoStore(get_settings())


def test_dynamo_users_and_jobs(dynamo):
    dynamo.put_user("u1", {"email": "u1@example.com"})
    assert dynamo.get_user("u1")["email"] == "u1@example.com"
    dynamo.put_job({"jobId": "j1", "status": "OPEN", "postedAt": 100, "title": "A"})
    dynamo.put_job({"jobId": "j2", "status": "OPEN", "postedAt": 200, "title": "B"})
    dynamo.put_job({"jobId": "j3", "status": "CLOSED", "postedAt": 300, "title": "C"})
    opens = dynamo.query_jobs_by_status("OPEN")
    assert [job["jobId"] for job in opens] == ["j2", "j1"]
    assert dynamo.get_job("j1")["title"] == "A"
    assert len(dynamo.scan_jobs()) == 3
    dynamo.delete_job("j1")
    assert dynamo.get_job("j1") is None
    dynamo.delete_user("u1")
    assert dynamo.get_user("u1") is None


def test_dynamo_applications_and_sparse_deadline(dynamo):
    dynamo.put_application(
        "u1", "j1", {"status": "applied", "deadlineDay": "2026-12-22", "updatedAt": 1}
    )
    dynamo.put_application("u1", "j2", {"status": "rejected", "updatedAt": 2})
    dynamo.put_application(
        "u2", "j3", {"status": "saved", "deadlineDay": "2026-12-22", "updatedAt": 3}
    )
    apps = dynamo.list_applications("u1")
    assert {app["jobId"] for app in apps} == {"j1", "j2"}
    assert [app["jobId"] for app in dynamo.list_applications("u1", status="rejected")] == [
        "j2"
    ]
    due = dynamo.applications_by_deadline_day("2026-12-22")
    assert {app["userId"] for app in due} == {"u1", "u2"}
    assert "j2" not in {app["jobId"] for app in due}
    dynamo.delete_user_applications("u1")
    assert dynamo.list_applications("u1") == []
    assert {app["userId"] for app in dynamo.applications_by_deadline_day("2026-12-22")} == {
        "u2"
    }


def test_dynamo_saved_searches_due_query(dynamo):
    dynamo.put_saved_search(
        "u1", "s1", {"frequency": "daily", "enabled": True, "nextRunAt": 100}
    )
    dynamo.put_saved_search("u1", "s2", {"frequency": "daily", "enabled": False})
    dynamo.put_saved_search(
        "u1", "s3", {"frequency": "daily", "enabled": True, "nextRunAt": 500}
    )
    dynamo.put_saved_search(
        "u2", "s4", {"frequency": "weekly", "enabled": True, "nextRunAt": 100}
    )
    due = dynamo.query_due_searches("daily", 200)
    assert [search["searchId"] for search in due] == ["s1"]
    assert [search["searchId"] for search in dynamo.query_due_searches("weekly", 200)] == [
        "s4"
    ]
    dynamo.delete_saved_search("u1", "s1")
    assert dynamo.get_saved_search("u1", "s1") is None
    dynamo.delete_user_saved_searches("u1")
    assert dynamo.list_saved_searches("u1") == []


def test_dynamo_agent_runs_quota_and_guards(dynamo):
    dynamo.put_agent_run("u1", "run1", {"status": "PENDING", "createdAt": 1, "updatedAt": 1})
    assert dynamo.claim_agent_run("u1", "run1", 2) is True
    assert dynamo.claim_agent_run("u1", "run1", 3) is False
    assert dynamo.get_agent_run("u1", "run1")["status"] == "RUNNING"
    ok, count = dynamo.increment_quota("u1", "2026-12-19", 2, 999)
    assert ok is True and count == 1
    ok, count = dynamo.increment_quota("u1", "2026-12-19", 2, 999)
    assert ok is True and count == 2
    ok, count = dynamo.increment_quota("u1", "2026-12-19", 2, 999)
    assert ok is False and count == 2
    assert dynamo.claim_request_guard("u1", "req-1", "run1", 999) is True
    assert dynamo.claim_request_guard("u1", "req-1", "run2", 999) is False
    assert dynamo.get_request_guard("u1", "req-1") == "run1"
    runs = dynamo.list_agent_runs("u1")
    assert [run["runId"] for run in runs] == ["run1"]
    cleanup = dynamo.list_runs_for_cleanup()
    assert [run["runId"] for run in cleanup] == ["run1"]
    dynamo.delete_user_agent_runs("u1")
    assert dynamo.list_agent_runs("u1") == []


def test_dynamo_outbox_pending_claim_and_retry(dynamo):
    dynamo.put_outbox(
        {
            "idempotencyKey": "e1",
            "userId": "u1",
            "template": "alert",
            "data": {},
            "status": "PENDING",
            "attempts": 0,
            "queue": "default",
            "queueName": "default",
            "nextAttemptAt": 100,
            "createdAt": 1,
        }
    )
    dynamo.put_outbox(
        {
            "idempotencyKey": "e1",
            "userId": "u1",
            "template": "changed",
            "data": {},
            "status": "PENDING",
            "attempts": 0,
            "queue": "default",
            "queueName": "default",
            "nextAttemptAt": 100,
            "createdAt": 2,
        }
    )
    assert dynamo.get_outbox("e1")["template"] == "alert"
    dynamo.put_outbox(
        {
            "idempotencyKey": "e2",
            "userId": "u1",
            "template": "alert",
            "data": {},
            "status": "PENDING",
            "attempts": 0,
            "queue": "default",
            "queueName": "default",
            "nextAttemptAt": 500,
            "createdAt": 1,
        }
    )
    pending = dynamo.pending_outbox("default", 200, 25)
    assert [item["idempotencyKey"] for item in pending] == ["e1"]
    assert dynamo.claim_outbox("e1", 200) is True
    assert dynamo.claim_outbox("e1", 200) is False
    assert dynamo.pending_outbox("default", 200, 25) == []
    dynamo.finish_outbox("e1", "PENDING", 1, "boom", 260)
    assert dynamo.pending_outbox("default", 200, 25) == []
    pending2 = dynamo.pending_outbox("default", 300, 25)
    assert [item["idempotencyKey"] for item in pending2] == ["e1"]
    assert pending2[0]["attempts"] == 1
    dynamo.claim_outbox("e1", 300)
    dynamo.finish_outbox("e1", "FAILED", 3, "boom", None)
    assert dynamo.get_outbox("e1")["status"] == "FAILED"
    assert [item["idempotencyKey"] for item in dynamo.pending_outbox("default", 10000, 25)] == [
        "e2"
    ]
    assert dynamo.retry_outbox("e1", 1000) is True
    retried = dynamo.get_outbox("e1")
    assert retried["status"] == "PENDING"
    assert retried["attempts"] == 0
    assert retried["queue"] == "default"
    assert {
        item["idempotencyKey"] for item in dynamo.pending_outbox("default", 1000, 25)
    } == {"e1", "e2"}
    dynamo.delete_user_outbox("u1")
    assert dynamo.list_outbox() == []
