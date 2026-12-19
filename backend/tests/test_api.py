from app.config import get_settings
from app.services import notifications
from app.services.notifications import sign_unsubscribe_token
from app.timeutil import day_string


def auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def test_health(client):
    resp = client.get("/api/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


def test_profile_lifecycle(client, sign):
    assert client.get("/api/me").status_code == 401
    headers = auth(sign(email="alice@example.com"))
    resp = client.get("/api/me", headers=headers)
    assert resp.status_code == 200
    body = resp.json()
    assert body["email"] == "alice@example.com"
    assert body["role"] == "user"
    assert body["skills"] == []
    assert body["emailOptIn"] is True
    patched = client.patch(
        "/api/me",
        headers=headers,
        json={
            "skills": ["python", "machine learning"],
            "targetRoles": ["ML Engineer"],
            "locations": ["Sydney"],
            "needsVisaSponsorship": True,
            "emailOptIn": False,
        },
    )
    assert patched.status_code == 200
    data = patched.json()
    assert data["skills"] == ["python", "machine learning"]
    assert data["needsVisaSponsorship"] is True
    assert data["emailOptIn"] is False
    admin_headers = auth(sign(user_id="admin-1", role="admin"))
    assert client.get("/api/me", headers=admin_headers).json()["role"] == "admin"


def test_invalid_tokens(client, sign):
    expired = auth(sign(exp_offset=-10))
    assert client.get("/api/me", headers=expired).status_code == 401
    assert client.get("/api/me", headers=auth("not-a-token")).status_code == 401
    assert client.get("/api/me", headers={"Authorization": "Basic abc"}).status_code == 401


def test_jobs_search_filters_and_pagination(client):
    resp = client.get("/api/jobs", params={"limit": 3})
    assert resp.status_code == 200
    body = resp.json()
    assert len(body["items"]) == 3
    assert body["nextToken"]
    assert "description" not in body["items"][0]
    second = client.get(
        "/api/jobs", params={"limit": 3, "nextToken": body["nextToken"]}
    ).json()
    assert len(second["items"]) == 3
    ids = {item["jobId"] for item in body["items"]} | {
        item["jobId"] for item in second["items"]
    }
    assert len(ids) == 6
    remote = client.get("/api/jobs", params={"remote": "true", "limit": 50}).json()["items"]
    assert remote and all(item["remote"] for item in remote)
    ml = client.get(
        "/api/jobs", params={"q": "machine learning", "limit": 50}
    ).json()["items"]
    assert ml
    assert any("Machine Learning" in item["title"] for item in ml)
    assert client.get("/api/jobs", params={"nextToken": "bogus"}).status_code == 400
    assert client.get("/api/jobs", params={"limit": 100}).status_code == 422


def test_job_detail_save_and_isolation(client, sign):
    alice = auth(sign(user_id="alice", email="alice@example.com"))
    bob = auth(sign(user_id="bob", email="bob@example.com"))
    detail = client.get("/api/jobs/ml-engineer-remote", headers=alice)
    assert detail.status_code == 200
    assert detail.json()["saved"] is False
    assert detail.json()["description"]
    assert client.get("/api/jobs/does-not-exist").status_code == 404
    saved = client.post("/api/jobs/ml-engineer-remote/save", headers=alice)
    assert saved.status_code == 200
    assert saved.json()["status"] == "saved"
    assert client.get("/api/jobs/ml-engineer-remote", headers=alice).json()["saved"] is True
    assert client.get("/api/jobs/ml-engineer-remote", headers=bob).json()["saved"] is False
    alice_apps = client.get("/api/applications", headers=alice).json()["items"]
    assert [app["jobId"] for app in alice_apps] == ["ml-engineer-remote"]
    assert client.get("/api/applications", headers=bob).json()["items"] == []
    assert (
        client.patch(
            "/api/applications/ml-engineer-remote", headers=bob, json={"status": "applied"}
        ).status_code
        == 404
    )
    unsaved = client.delete("/api/jobs/ml-engineer-remote/save", headers=alice)
    assert unsaved.json()["saved"] is False
    assert client.get("/api/jobs/ml-engineer-remote", headers=alice).json()["saved"] is False


def test_applications_tracker_deadline_day(client, sign):
    alice = auth(sign(user_id="alice"))
    detail = client.get("/api/jobs/ml-engineer-remote").json()
    created = client.post(
        "/api/applications",
        headers=alice,
        json={"jobId": "ml-engineer-remote", "status": "applied", "notes": "sent cv"},
    )
    assert created.status_code == 201
    body = created.json()
    assert body["status"] == "applied"
    assert body["appliedAt"]
    assert body["deadlineDay"] == day_string(detail["deadline"])
    rejected = client.patch(
        "/api/applications/ml-engineer-remote",
        headers=alice,
        json={"status": "rejected"},
    )
    assert rejected.status_code == 200
    assert "deadlineDay" not in rejected.json()
    interview = client.patch(
        "/api/applications/ml-engineer-remote",
        headers=alice,
        json={"status": "interview", "notes": "round two"},
    ).json()
    assert interview["deadlineDay"] == day_string(detail["deadline"])
    assert interview["notes"] == "round two"
    listed = client.get(
        "/api/applications", params={"status": "interview"}, headers=alice
    ).json()["items"]
    assert len(listed) == 1
    assert listed[0]["job"]["title"] == detail["title"]
    assert client.post(
        "/api/applications", headers=alice, json={"jobId": "missing"}
    ).status_code == 404
    assert client.post(
        "/api/applications", headers=alice, json={"jobId": "ml-intern-remote"}
    ).status_code == 201
    page = client.get(
        "/api/applications", params={"limit": 1}, headers=alice
    ).json()
    assert len(page["items"]) == 1 and page["nextToken"]


def test_saved_searches_crud(client, sign):
    alice = auth(sign(user_id="alice"))
    bob = auth(sign(user_id="bob"))
    created = client.post(
        "/api/saved-searches",
        headers=alice,
        json={
            "name": "Remote ML",
            "filters": {"q": "machine learning", "remote": True},
            "frequency": "daily",
        },
    )
    assert created.status_code == 201
    search = created.json()
    assert search["nextRunAt"] is not None
    assert search["enabled"] is True
    paused = client.patch(
        f"/api/saved-searches/{search['searchId']}",
        headers=alice,
        json={"enabled": False},
    ).json()
    assert "nextRunAt" not in paused
    resumed = client.patch(
        f"/api/saved-searches/{search['searchId']}",
        headers=alice,
        json={"enabled": True, "frequency": "weekly"},
    ).json()
    assert resumed["nextRunAt"] is not None
    assert resumed["frequency"] == "weekly"
    assert (
        client.patch(
            f"/api/saved-searches/{search['searchId']}",
            headers=bob,
            json={"name": "stolen"},
        ).status_code
        == 404
    )
    assert (
        client.delete(
            f"/api/saved-searches/{search['searchId']}", headers=bob
        ).status_code
        == 404
    )
    assert (
        client.delete(
            f"/api/saved-searches/{search['searchId']}", headers=alice
        ).json()["deleted"]
        is True
    )
    assert client.get("/api/saved-searches", headers=alice).json()["items"] == []
    assert (
        client.delete(
            f"/api/saved-searches/{search['searchId']}", headers=alice
        ).status_code
        == 404
    )


def test_unsubscribe(client, sign):
    alice = auth(sign(user_id="alice", email="alice@example.com"))
    client.get("/api/me", headers=alice)
    token = sign_unsubscribe_token("alice", "test-secret")
    resp = client.post("/api/unsubscribe", json={"token": token})
    assert resp.status_code == 200
    assert resp.json()["unsubscribed"] is True
    assert client.get("/api/me", headers=alice).json()["emailOptIn"] is False
    assert client.post("/api/unsubscribe", json={"token": "bad"}).status_code == 400
    assert client.post(
        "/api/unsubscribe", json={"token": sign_unsubscribe_token("ghost", "test-secret")}
    ).status_code == 404


def test_admin_endpoints(client, sign):
    alice = auth(sign(user_id="alice"))
    admin = auth(sign(user_id="admin", role="admin"))
    job = {
        "jobId": "new-job-1",
        "title": "New Job",
        "company": "NewCo",
        "postedAt": 1797700000,
        "description": "A new job",
    }
    assert client.post("/api/admin/jobs", headers=alice, json={"jobs": [job]}).status_code == 403
    created = client.post("/api/admin/jobs", headers=admin, json={"jobs": [job]})
    assert created.status_code == 200
    assert created.json() == {"created": 1, "updated": 0}
    again = client.post("/api/admin/jobs", headers=admin, json={"jobs": [job]})
    assert again.json() == {"created": 0, "updated": 1}
    notifications.queue_email(
        client.store,
        get_settings(),
        idempotency_key="email-1",
        user_id="alice",
        template="reminder",
        data={"jobTitle": "X", "company": "Y", "deadlineDay": "2026-12-22"},
    )
    out = client.get("/api/admin/outbox", headers=admin)
    assert out.status_code == 200
    keys = [item["idempotencyKey"] for item in out.json()["items"]]
    assert "email-1" in keys
    assert client.get("/api/admin/outbox", headers=alice).status_code == 403
    assert client.post("/api/admin/outbox/email-1/retry", headers=admin).status_code == 409
    client.store.finish_outbox("email-1", "FAILED", 3, "boom", None)
    retried = client.post("/api/admin/outbox/email-1/retry", headers=admin)
    assert retried.status_code == 200
    assert retried.json()["status"] == "PENDING"
    assert client.post("/api/admin/outbox/missing/retry", headers=admin).status_code == 404


def test_delete_account_removes_data(client, sign):
    alice = auth(sign(user_id="alice", email="alice@example.com"))
    client.get("/api/me", headers=alice)
    client.post("/api/jobs/ml-engineer-remote/save", headers=alice)
    client.post("/api/saved-searches", headers=alice, json={"name": "s"})
    notifications.queue_email(
        client.store,
        get_settings(),
        idempotency_key="e1",
        user_id="alice",
        template="reminder",
        data={},
    )
    resp = client.delete("/api/me", headers=alice)
    assert resp.status_code == 200
    assert client.store.get_user("alice") is None
    assert client.store.list_applications("alice") == []
    assert client.store.list_saved_searches("alice") == []
    assert client.store.list_outbox() == []


def test_origin_header_required(client, monkeypatch):
    monkeypatch.setenv("ORIGIN_HEADER", "secret-origin")
    assert client.get("/api/health").status_code == 403
    ok = client.get("/api/health", headers={"x-origin-verify": "secret-origin"})
    assert ok.status_code == 200


def test_recommended_uses_profile_and_personalizes(client, sign):
    alice = auth(sign(user_id="alice", email="a@example.com"))
    bob = auth(sign(user_id="bob", email="b@example.com"))
    assert client.get("/api/jobs/recommended").status_code == 401
    client.patch(
        "/api/me",
        headers=alice,
        json={
            "skills": ["machine learning", "python"],
            "targetRoles": ["Machine Learning Engineer"],
            "locations": ["Sydney"],
        },
    )
    items = client.get("/api/jobs/recommended", headers=alice).json()["items"]
    assert items
    assert items[0]["saved"] is False
    client.post("/api/jobs/ml-engineer-remote/save", headers=alice)
    items2 = client.get("/api/jobs/recommended", headers=alice).json()["items"]
    flags = {item["jobId"]: item["saved"] for item in items2}
    assert flags.get("ml-engineer-remote") is True
    client.patch(
        "/api/applications/ml-engineer-remote",
        headers=alice,
        json={"status": "applied"},
    )
    items3 = client.get("/api/jobs/recommended", headers=alice).json()["items"]
    assert "ml-engineer-remote" not in {item["jobId"] for item in items3}
    bob_items = client.get("/api/jobs/recommended", headers=bob).json()["items"]
    assert all("saved" in item and item["saved"] is False for item in bob_items)
