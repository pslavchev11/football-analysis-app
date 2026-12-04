"""Offline: the llama-server client against a mock transport, the slot, and the model tables."""

import json
import threading

import httpx
import pytest

from scoutiq.llm import client as llm_client
from scoutiq.llm import db
from scoutiq.llm.client import FakeClient, LlamaServerClient, LLMBusy, LLMError

SCHEMA = {"type": "object"}
MESSAGES = [{"role": "system", "content": "rules"}, {"role": "user", "content": "facts"}]


def server(handler) -> LlamaServerClient:
    return LlamaServerClient(transport=httpx.MockTransport(handler))


def completion(content, finish_reason="stop", status=200):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(status, json={
            "choices": [{"finish_reason": finish_reason,
                         "message": {"role": "assistant", "content": content}}],
            "usage": {"prompt_tokens": 900, "completion_tokens": 120}})
    return handler


# --- health -------------------------------------------------------------------------------------


def test_health_ready_reports_the_file_the_server_loaded():
    def handler(request):
        if request.url.path == "/health":
            return httpx.Response(200, json={"status": "ok"})
        assert request.url.path == "/props"
        return httpx.Response(200, json={"model_path": r"C:\models\Ministral-3-8B-Instruct-2512-Q4_K_M.gguf"})

    assert server(handler).health() == {
        "ok": True, "state": "ready", "model": "Ministral-3-8B-Instruct-2512-Q4_K_M"}


def test_health_ready_without_props_falls_back_to_the_configured_name():
    def handler(request):
        return httpx.Response(200 if request.url.path == "/health" else 404, json={"status": "ok"})

    assert server(handler).health()["model"] == "scoutiq-llm"


def test_health_loading_is_not_down():
    def handler(request):
        return httpx.Response(503, json={"error": {"code": 503, "message": "Loading model",
                                                   "type": "unavailable_error"}})

    assert server(handler).health() == {"ok": False, "state": "loading", "model": None}


def test_health_down_on_connection_error_and_on_other_errors():
    def refused(request):
        raise httpx.ConnectError("refused")

    assert server(refused).health() == {"ok": False, "state": "down", "model": None}
    assert server(lambda request: httpx.Response(500)).health()["state"] == "down"


def test_health_of_a_hosted_api_uses_the_models_endpoint():
    def handler(request):
        return httpx.Response(200 if request.url.path == "/v1/models" else 404, json={"data": []})

    hosted = LlamaServerClient("https://api.example.com", "some-model", "secret",
                               transport=httpx.MockTransport(handler))
    assert hosted.health()["state"] == "ready" and hosted.local is False
    assert LlamaServerClient().local is True


# --- completion ---------------------------------------------------------------------------------


def test_complete_json_sends_the_constrained_request():
    seen = {}

    def handler(request):
        seen["path"], seen["body"] = request.url.path, json.loads(request.content)
        seen["auth"] = request.headers.get("authorization")
        return completion('{"lines": []}')(request)

    c = LlamaServerClient(api_key="secret", transport=httpx.MockTransport(handler))
    assert c.complete_json(MESSAGES, SCHEMA) == {"lines": []}
    body = seen["body"]
    assert seen["path"] == "/v1/chat/completions" and seen["auth"] == "Bearer secret"
    assert (body["temperature"], body["seed"], body["max_tokens"], body["stream"]) == (0.2, 7, 400, False)
    assert body["messages"] == MESSAGES
    assert body["response_format"] == {
        "type": "json_schema", "json_schema": {"name": "answer", "strict": True, "schema": SCHEMA}}
    assert c.last_stats["usage"]["completion_tokens"] == 120


@pytest.mark.parametrize("handler", [
    completion('{"lines": [{"text": "cut sh', finish_reason="length"),  # max_tokens hit mid-object
    completion(""),
    completion("not json"),
    completion("[1, 2]"),
    completion('{"lines": []}', status=500),
    lambda request: httpx.Response(200, json={"unexpected": True}),
])
def test_complete_json_raises_llm_error(handler):
    with pytest.raises(LLMError):
        server(handler).complete_json(MESSAGES, SCHEMA)


def test_timeout_and_connection_errors_become_llm_error():
    def timeout(request):
        raise httpx.ReadTimeout("slow")

    def refused(request):
        raise httpx.ConnectError("refused")

    for handler in (timeout, refused):
        with pytest.raises(LLMError):
            server(handler).complete_json(MESSAGES, SCHEMA)


# --- fake, slot, settings -----------------------------------------------------------------------


def test_fake_client_plays_its_script_and_records_prompts():
    fake = FakeClient([{"a": 1}, LLMError("boom")])
    assert fake.health() == {"ok": True, "state": "ready", "model": "fake-model"}
    assert fake.complete_json(MESSAGES, SCHEMA) == {"a": 1}
    with pytest.raises(LLMError, match="boom"):
        fake.complete_json(MESSAGES, SCHEMA)
    with pytest.raises(LLMError):  # the script ran out
        fake.complete_json(MESSAGES, SCHEMA)
    assert len(fake.calls) == 3 and fake.calls[0]["messages"] == MESSAGES
    assert FakeClient(state="loading").health() == {"ok": False, "state": "loading", "model": None}


def test_a_second_job_is_told_the_model_is_busy(monkeypatch):
    monkeypatch.setattr(llm_client, "BUSY_AFTER", 0.05)
    outcome = []

    def second_job():
        try:
            with llm_client.slot():
                outcome.append("ran")
        except LLMBusy as exc:
            outcome.append(str(exc))

    with llm_client.slot():
        t = threading.Thread(target=second_job)
        t.start()
        t.join()
    assert outcome == ["The model is busy with another report."]
    second_job()  # the slot is free again
    assert outcome[-1] == "ran"


def test_get_client_reads_settings_and_can_be_replaced(monkeypatch):
    llm_client.use(None)
    monkeypatch.setenv("SCOUTIQ_LLM_URL", "http://127.0.0.1:9999/")
    monkeypatch.setenv("SCOUTIQ_LLM_MODEL", "other")
    monkeypatch.setenv("SCOUTIQ_LLM_TIMEOUT", "not a number")
    c = llm_client.get_client()
    assert (c.url, c.model, c.local) == ("http://127.0.0.1:9999", "other", True)
    assert llm_client.get_client() is c  # same settings, same connection
    fake = FakeClient()
    llm_client.use(fake)
    assert llm_client.get_client() is fake


# --- storage ------------------------------------------------------------------------------------


def test_model_tables_are_created_next_to_the_live_tables():
    conn = db.connect()
    tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    assert {"llm_report", "llm_log", "llm_feedback", "playbook_note", "playbook_meta", "http_cache"} <= tables
    assert db.connect() is conn
    assert db.has_vec() is True  # this Python can load extensions; the fallback has its own test

    db.log_call("report", "key", "how_they_play", 2, MESSAGES + [{"role": "assistant", "content": "{}"}],
                '{"lines": []}', ["line 1: number:60"], 1.5)
    row = conn.execute("SELECT kind, cache_key, section, attempt, system, user, output, errors, seconds "
                       "FROM llm_log").fetchone()
    assert row[:5] == ("report", "key", "how_they_play", 2, "rules")
    assert row[5] == "[user] facts\n\n[assistant] {}" and row[7] == "line 1: number:60" and row[8] == 1.5
