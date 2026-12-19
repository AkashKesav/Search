from app.auth import Principal
from app.clients import set_model_override
from app.models import AgentRunCreate
from app.services import agent as agent_service


def auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


class ScriptedModel:
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []

    def converse(self, *, system, messages, tools=None):
        self.calls.append({"system": system, "messages": messages, "tools": tools})
        if not self.responses:
            return text_response("done")
        return self.responses.pop(0)


def tool_response(name, inp, tool_id="tool-1", text=None):
    content = []
    if text:
        content.append({"text": text})
    content.append({"toolUse": {"toolUseId": tool_id, "name": name, "input": inp}})
    return {
        "output": {"message": {"role": "assistant", "content": content}},
        "stopReason": "tool_use",
        "usage": {"inputTokens": 100, "outputTokens": 20},
    }


def text_response(text):
    return {
        "output": {"message": {"role": "assistant", "content": [{"text": text}]}},
        "stopReason": "end_turn",
        "usage": {"inputTokens": 50, "outputTokens": 10},
    }


def start(client, headers, message, **extra):
    return client.post(
        "/api/agent/runs", headers=headers, json={"message": message, **extra}
    )


def test_agent_tool_loop_and_steps(client, sign):
    headers = auth(sign(user_id="alice", email="alice@example.com"))
    fake = ScriptedModel(
        [
            tool_response("search_jobs", {"query": "machine learning", "remote": True}),
            text_response("I found some great ML roles for you."),
        ]
    )
    set_model_override(fake)
    resp = start(client, headers, "find remote ML jobs")
    assert resp.status_code == 202
    run_id = resp.json()["runId"]
    assert resp.json()["status"] == "PENDING"
    run = client.get(f"/api/agent/runs/{run_id}", headers=headers).json()
    assert run["status"] == "COMPLETED"
    assert run["result"] == "I found some great ML roles for you."
    assert run["usage"] == {"inputTokens": 150, "outputTokens": 30}
    tool_steps = [step for step in run["steps"] if step["type"] == "tool"]
    assert tool_steps[0]["tool"] == "search_jobs"
    assert "result" in tool_steps[0]
    tool_result_blocks = [
        block["toolResult"]
        for message in fake.calls[1]["messages"]
        for block in message["content"]
        if isinstance(block, dict) and "toolResult" in block
    ]
    assert tool_result_blocks[0]["content"][0]["json"]["count"] >= 1
    assert len(fake.calls) == 2
    assert len(fake.calls[0]["tools"]) == 14
    assert fake.calls[0]["system"][0]["text"].startswith("You are the job search assistant")
    assert fake.calls[0]["system"][1] == {"cachePoint": {"type": "default"}}
    followup = ScriptedModel([text_response("Follow-up done")])
    set_model_override(followup)
    start(client, headers, "what did you find earlier?")
    first_messages = followup.calls[0]["messages"]
    assert any("find remote ML jobs" in m["content"][0].get("text", "") for m in first_messages)


def test_agent_confirmation_flow(client, sign):
    headers = auth(sign(user_id="alice", email="alice@example.com"))
    client.post("/api/jobs/ml-engineer-remote/save", headers=headers)
    fake = ScriptedModel(
        [
            tool_response("unsave_job", {"jobId": "ml-engineer-remote"}),
            text_response("I proposed removing the saved job. Please confirm."),
        ]
    )
    set_model_override(fake)
    run_id = start(client, headers, "remove my saved job").json()["runId"]
    run = client.get(f"/api/agent/runs/{run_id}", headers=headers).json()
    assert run["status"] == "COMPLETED"
    assert run["proposedActions"][0]["tool"] == "unsave_job"
    assert run["proposedActions"][0]["status"] == "proposed"
    assert client.get("/api/jobs/ml-engineer-remote", headers=headers).json()["saved"] is True
    confirm = client.post(f"/api/agent/runs/{run_id}/confirm", headers=headers, json={})
    assert confirm.status_code == 200
    assert confirm.json()["proposedActions"][0]["status"] == "applied"
    assert client.get("/api/jobs/ml-engineer-remote", headers=headers).json()["saved"] is False
    again = client.post(f"/api/agent/runs/{run_id}/confirm", headers=headers, json={})
    assert again.status_code == 409
    unknown = client.post(
        f"/api/agent/runs/{run_id}/confirm", headers=headers, json={"actionIds": ["nope"]}
    )
    assert unknown.status_code in {400, 409}


def test_agent_write_tool_runs_immediately(client, sign):
    headers = auth(sign(user_id="alice", email="alice@example.com"))
    fake = ScriptedModel(
        [
            tool_response(
                "create_saved_search",
                {"name": "ML alert", "filters": {"q": "machine learning"}, "frequency": "daily"},
            ),
            text_response("Saved search created."),
        ]
    )
    set_model_override(fake)
    run_id = start(client, headers, "create a saved search for ML").json()["runId"]
    run = client.get(f"/api/agent/runs/{run_id}", headers=headers).json()
    assert run["status"] == "COMPLETED"
    searches = client.get("/api/saved-searches", headers=headers).json()["items"]
    assert searches and searches[0]["name"] == "ML alert"
    assert run["proposedActions"] == []


def test_agent_max_turns(client, sign):
    headers = auth(sign(user_id="alice", email="alice@example.com"))
    fake = ScriptedModel(
        [tool_response("get_current_time", {}, tool_id=f"t{i}") for i in range(8)]
    )
    set_model_override(fake)
    run_id = start(client, headers, "loop forever").json()["runId"]
    run = client.get(f"/api/agent/runs/{run_id}", headers=headers).json()
    assert run["status"] == "FAILED"
    assert run["error"] == "max_turns"
    assert len(fake.calls) == 8


def test_agent_guardrail_block(client, sign):
    headers = auth(sign(user_id="alice", email="alice@example.com"))
    fake = ScriptedModel(
        [
            {
                "output": {
                    "message": {"role": "assistant", "content": [{"text": "blocked"}]}
                },
                "stopReason": "guardrail_intervened",
                "usage": {},
            }
        ]
    )
    set_model_override(fake)
    run_id = start(client, headers, "do something bad").json()["runId"]
    run = client.get(f"/api/agent/runs/{run_id}", headers=headers).json()
    assert run["status"] == "FAILED"
    assert run["error"] == "policy_blocked"


def test_agent_quota_and_global_cap(client, sign, monkeypatch):
    monkeypatch.setenv("USER_DAILY_RUN_LIMIT", "2")
    headers = auth(sign(user_id="alice", email="alice@example.com"))
    set_model_override(ScriptedModel([]))
    assert start(client, headers, "first").status_code == 202
    assert start(client, headers, "second").status_code == 202
    assert start(client, headers, "third").status_code == 429
    monkeypatch.setenv("GLOBAL_DAILY_RUN_LIMIT", "3")
    other = auth(sign(user_id="bob", email="bob@example.com"))
    assert start(client, other, "ok").status_code == 202
    assert start(client, other, "capped").status_code == 503


def test_agent_idempotent_client_request_id(client, sign):
    headers = auth(sign(user_id="alice", email="alice@example.com"))
    set_model_override(ScriptedModel([]))
    first = start(client, headers, "hi", clientRequestId="req-1")
    second = start(client, headers, "hi", clientRequestId="req-1")
    assert first.status_code == 202 and second.status_code == 202
    assert first.json()["runId"] == second.json()["runId"]
    runs = client.get("/api/agent/runs", headers=headers).json()["items"]
    assert len([r for r in runs if r["runId"] == first.json()["runId"]]) == 1


def test_agent_disabled(client, sign, monkeypatch):
    monkeypatch.setenv("AGENT_ENABLED", "false")
    headers = auth(sign(user_id="alice", email="alice@example.com"))
    assert start(client, headers, "hi").status_code == 503


def test_agent_run_isolation(client, sign):
    alice = auth(sign(user_id="alice", email="alice@example.com"))
    bob = auth(sign(user_id="bob", email="bob@example.com"))
    set_model_override(ScriptedModel([text_response("done")]))
    run_id = start(client, alice, "hi").json()["runId"]
    assert client.get(f"/api/agent/runs/{run_id}", headers=bob).status_code == 404
    assert (
        client.post(f"/api/agent/runs/{run_id}/confirm", headers=bob, json={}).status_code
        == 404
    )
    bob_runs = client.get("/api/agent/runs", headers=bob).json()["items"]
    assert bob_runs == []


def test_start_run_invoke_failure_marks_failed(store):
    from app.config import get_settings

    settings = get_settings()
    principal = Principal(user_id="u1", email="u1@example.com")
    run, created = agent_service.start_run(
        store,
        settings,
        principal,
        AgentRunCreate(message="hi"),
        lambda _run: (_ for _ in ()).throw(RuntimeError("invoke failed")),
    )
    assert created is False
    assert run["status"] == "FAILED"
    assert run["error"] == "invoke_failed"


def test_tool_validation_and_unknown_tool(store):
    from app.config import get_settings

    settings = get_settings()
    invalid = agent_service._execute_tool(store, settings, "u1", "get_job", {})
    assert "error" in invalid
    unknown = agent_service._execute_tool(store, settings, "u1", "nope", {})
    assert unknown["error"].startswith("Unknown tool")
    write_ok = agent_service._execute_tool(
        store, settings, "u1", "get_current_time", {}
    )
    assert "now" in write_ok


def test_agent_failure_logs_event(store, caplog):
    import logging

    from app.config import get_settings
    from app.timeutil import now_ts

    caplog.set_level(logging.INFO, logger="job_search")
    settings = get_settings()
    now = now_ts()
    store.put_agent_run(
        "u1",
        "run-log",
        {
            "status": "PENDING",
            "message": "hi",
            "steps": [],
            "proposedActions": [],
            "usage": {},
            "createdAt": now,
            "updatedAt": now,
        },
    )
    fake = ScriptedModel(
        [
            {
                "output": {
                    "message": {"role": "assistant", "content": [{"text": "blocked"}]}
                },
                "stopReason": "guardrail_intervened",
                "usage": {},
            }
        ]
    )
    run = agent_service.execute_run(
        "u1", "run-log", store=store, settings=settings, model=fake
    )
    assert run["status"] == "FAILED"
    assert '"event": "agent_run_failed"' in caplog.text
